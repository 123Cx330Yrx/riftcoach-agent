"""Normal composed HTTP entry with real SQL/Memory/Evidence; external IO scripted."""
import json
import os
from datetime import datetime, timezone
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app.api.actor import StaticActorContextProvider
from app.api.composition import create_composed_app
from app.memory.models import RelationshipRole
from app.persistence.memory_context_repository import PostgresMemoryContextRepository
from app.persistence.player_records import PlayerAliasRecord
from app.persistence.terminal_turn_writer import PostgresTerminalTurnWriter
from app.product import sol_contract as responses_product, sol_chat_contract as chat_product, player_wording_worker
from app.product import observed_role_worker
from app.tasks.models import TaskPublicationMode
from tests.memory_candidate_postgres_support import seed_conversation
from tests.test_evidence_product_api_postgres import migrated_product_api
from tests.test_natural_duty_worker_postgres import no_external_services
from tests.test_sol_worker_continuation_postgres import continued_api, setup_worker, resume


@pytest.mark.parametrize('conversation_bound,role', [(False, RelationshipRole.OBSERVED),
    (True, RelationshipRole.OBSERVED), (True, RelationshipRole.SELF)])
@pytest.mark.parametrize('product', [responses_product, chat_product, player_wording_worker, observed_role_worker],
                         ids=['responses', 'chat', 'wording', 'observed-role'])
def test_composed_api_binds_evidence_and_observed_conversation(
    continued_api, tmp_path, monkeypatch, conversation_bound, role, product,
):
    _, _, repo, _ = continued_api
    factory = repo._session_factory
    subject, relationship, conversation = seed_conversation(factory, number=901,
        owner_id='owner-1', role=role)
    with factory.begin() as session:
        session.add(PlayerAliasRecord(player_alias_id=uuid4(), player_subject_id=subject,
            routing_region='asia', game_name='DemoPlayer', tag_line='TEST',
            normalized_riot_id_hash='a' * 64,
            first_seen_at=datetime.now(timezone.utc), last_seen_at=datetime.now(timezone.utc)))
    env = dict(DATABASE_URL=os.environ['RIFTCOACH_TEST_DATABASE_URL'],
        RIFTCOACH_API_PROFILE='test', RIFTCOACH_LOCAL_OWNER_ID='owner-1',
        RIFTCOACH_RUNS_ROOT=str(tmp_path), RIFTCOACH_TASK_PUBLICATION_MODE='evidence_bound_v1')
    if product in (player_wording_worker, observed_role_worker):
        env['RIFTCOACH_TASK_GENERATION_PROFILE'] = product.WORKER_PROFILE
    def client(owner):
        return TestClient(create_composed_app(environment=env,
            actor_provider=StaticActorContextProvider(owner_id=owner, profile='test')))
    with client('owner-1') as owner, client('owner-2') as other:
        path = f'/conversations/{conversation}/reviews/recent' if conversation_bound else '/reviews/recent'
        payload = dict(count=5, queue=420, focus='overall')
        if not conversation_bound:
            payload.update(riot_id='DemoPlayer#TEST', routing_region='asia')
        # Publication mode is server-selected, never a client bypass.
        assert owner.post(path, headers={'Idempotency-Key': 'forged-mode'},
            json={**payload, 'publication_mode': 'legacy'}).status_code == 422
        assert owner.post(path, headers={'Idempotency-Key': 'forged-purpose'},
            json={**payload, 'product_task_purpose': 'self'}).status_code == 422
        response = owner.post(path, headers={'Idempotency-Key': 'normal-product-entry'}, json=payload)
        assert response.status_code == 202, response.text
        task, run = UUID(response.json()['task_id']), response.json()['run_id']
        stored = repo.get_by_task_id(owner_id='owner-1', task_id=task)
        assert stored.publication_mode is TaskPublicationMode.EVIDENCE_BOUND_V1
        if product in (player_wording_worker, observed_role_worker):
            from app.product.generation_binding import capture
            assert stored.generation_binding == capture(product.WORKER_PROFILE)
            assert owner.post(path, headers={'Idempotency-Key': 'forged-generation'},
                json={**payload, 'generation_binding': stored.generation_binding}).status_code == 422
        if conversation_bound:
            assert stored.conversation_binding.relationship_role is role
            assert other.post(path, headers={'Idempotency-Key': 'foreign'}, json=payload).status_code == 404
        make, summary, factories, requests = setup_worker(tmp_path, monkeypatch, repo,
            contract=product, profile=product.WORKER_PROFILE,
            memory_repository=PostgresMemoryContextRepository(factory),
            terminal_turn_writer=PostgresTerminalTurnWriter(factory, runs_root=tmp_path))
        worker, route = make()
        if product is observed_role_worker and (not conversation_bound or role is not RelationshipRole.OBSERVED):
            assert worker.run_once().status.value == 'paused'
            paused = repo.get_by_task_id(owner_id='owner-1', task_id=task)
            assert paused.recovery_reason == 'generation_purpose_mismatch'
            assert summary.reads == 0 and not factories and not requests
            assert worker.run_once().status.value == 'idle'
            return
        if conversation_bound:
            route.candidate.max_new_models = 3
            assert worker.run_once().status.value == 'paused'
            state = owner.get(f'/tasks/{task}/continuation').json()
            assert resume(owner, task, state['checkpoint_sha256'], 'entry-continue').status_code == 200
            worker, _ = make()
        result = worker.run_once()
        assert result.status.value == 'succeeded', owner.get(f'/tasks/{task}/continuation').json().get('reason')
        assert worker.run_once().status.value == 'idle'
        assert summary.reads == 1
        assert owner.get(f'/runs/{run}/report').status_code == 200
        assert owner.get(f'/runs/{run}/evidence').status_code == 200
        assert other.get(f'/runs/{run}/evidence').status_code == 404
        assert other.get(f'/runs/{run}/report').status_code == 404
        total = owner.get(f'/runs/{run}/usage').json()['session_accounting']
        assert total['requests_reserved'] == 4 and total['known_tokens'] == 80
        expected_purpose = role.value if conversation_bound else 'unbound'
        private = tmp_path / run / '.continuation'
        guard = json.loads((private/'session/guard.json').read_bytes())
        assert guard['binding']['product_task_purpose'] == expected_purpose
        if product is observed_role_worker:
            assert guard['binding']['generation_binding'] == stored.generation_binding
            assert guard['binding']['execution_contract']['version'] == '1.7.12'
            assert [len(f.providers[run].generator.requests) for f in factories] == [2, 0]
            for req in factories[0].providers[run].generator.requests:
                assert observed_role_worker.PLAYER_COPY in req.messages[0].content
                assert '方向相反' in req.messages[1].content
        for path in (private/'session/operations').glob('*-intent.json'):
            value = json.loads(path.read_bytes())
            if value['kind'] != 'model':
                continue
            request = value['request']
            system = '\n'.join(m['content'] or '' for m in request['messages'] if m['role'] == 'system')
            assert f'trusted_product_task_purpose={expected_purpose}' in system
            context = request['metadata'].get(product.CONTEXT)
            if context:
                assert json.loads(context['data_json'])['product_task_purpose'] == expected_purpose
        if conversation_bound:
            assert summary.calls[0][0] == 'build_by_puuid'
            assert summary.calls[0][1]['puuid'] == 'PUUID_MEMORY_901'
            reports = sorted((tmp_path / run / '.continuation/segments').glob('*/' + run + '/inputs/deterministic_report.md'))
            assert len(reports) == 2 and reports[0].read_bytes() == reports[1].read_bytes()
            response = owner.get(f'/conversations/{conversation}/messages')
            assert response.status_code == 200, response.text
            messages = response.json()['items']
            assert len([m for m in messages if m['role'] == 'assistant']) == 1
            with factory() as session:
                assert session.scalar(sa.text('SELECT count(*) FROM training_progress_events')) == 0
            assert requests == [[200], [200]]
        else:
            assert requests == [[200, 200]]

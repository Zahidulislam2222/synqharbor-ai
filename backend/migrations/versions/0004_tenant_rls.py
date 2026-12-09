"""PostgreSQL row-level security: tenant rows are visible only inside the bound user's workspaces.

The application sets two transaction-local settings (app.database.bind_tenant):
`synq.user_id` for a signed-in request and `synq.scope = 'system'` for the worker,
operator tools and the token-authorized invitation lookup. The policies apply to
the restricted runtime role; the migration role owns the tables and is exempt
(RLS is enabled, not forced), so migrations and the lookup function keep working.
Other dialects (SQLite tests) have no RLS and skip this revision's DDL.
All SQL is literal; per-table statements are built server-side with format('%I').
"""
from alembic import op

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None

# ALTER TABLE ... ENABLE ROW LEVEL SECURITY and CREATE POLICY take ACCESS EXCLUSIVE
# locks. The release procedure stops the API and worker before migrating; this bound
# makes a migration started beside live traffic fail fast instead of stalling it.
LOCK_TIMEOUT = "SET LOCAL lock_timeout = '5s'"

# Owned by the migration role, so its read of memberships is not itself filtered
# (which would recurse). It returns only the bound user's workspace ids. The search
# path names pg_temp last and the table is schema-qualified, so a temporary table
# cannot stand in for memberships. EXECUTE is revoked from PUBLIC so other roles on a
# shared server cannot enumerate memberships; the runtime grant step
# (infra/backend/bootstrap_database.py --grant-runtime) gives it to the runtime role.
VISIBLE_WORKSPACES = """
CREATE FUNCTION public.synq_visible_workspaces() RETURNS SETOF varchar
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT workspace_id FROM public.memberships
    WHERE user_id = NULLIF(current_setting('synq.user_id', true), '')
$$;
REVOKE ALL ON FUNCTION public.synq_visible_workspaces() FROM PUBLIC
"""

# Tables whose rows belong to exactly one workspace through workspace_id.
WORKSPACE_TABLES = """
DO $$
DECLARE target text;
BEGIN
    FOREACH target IN ARRAY ARRAY['invitations', 'tasks', 'artifacts', 'approvals', 'messages',
        'audit_events', 'agent_runs', 'deliveries', 'workspace_execution', 'knowledge_sources',
        'repository_grants', 'release_intents']
    LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', target);
        EXECUTE format('CREATE POLICY tenant_isolation ON %I '
            'USING (current_setting(''synq.scope'', true) = ''system'' '
            'OR workspace_id IN (SELECT public.synq_visible_workspaces())) '
            'WITH CHECK (current_setting(''synq.scope'', true) = ''system'' '
            'OR workspace_id IN (SELECT public.synq_visible_workspaces()))', target);
    END LOOP;
END
$$
"""

# A creator adds their own owner membership before any membership exists.
MEMBERSHIPS = """
ALTER TABLE memberships ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON memberships
    USING (current_setting('synq.scope', true) = 'system'
           OR workspace_id IN (SELECT public.synq_visible_workspaces()))
    WITH CHECK (current_setting('synq.scope', true) = 'system'
           OR workspace_id IN (SELECT public.synq_visible_workspaces())
           OR (user_id = NULLIF(current_setting('synq.user_id', true), '')
               AND workspace_id IN (SELECT id FROM workspaces
                                    WHERE owner_id = NULLIF(current_setting('synq.user_id', true), ''))))
"""

WORKSPACES = """
ALTER TABLE workspaces ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON workspaces
    USING (current_setting('synq.scope', true) = 'system'
           OR id IN (SELECT public.synq_visible_workspaces())
           OR owner_id = NULLIF(current_setting('synq.user_id', true), ''))
    WITH CHECK (current_setting('synq.scope', true) = 'system'
           OR id IN (SELECT public.synq_visible_workspaces())
           OR owner_id = NULLIF(current_setting('synq.user_id', true), ''))
"""

# Run events have no workspace column; they follow their run's visibility.
RUN_EVENTS = """
ALTER TABLE run_events ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON run_events
    USING (current_setting('synq.scope', true) = 'system'
           OR EXISTS (SELECT 1 FROM agent_runs r WHERE r.id = run_events.run_id))
    WITH CHECK (current_setting('synq.scope', true) = 'system'
           OR EXISTS (SELECT 1 FROM agent_runs r WHERE r.id = run_events.run_id))
"""


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for statement in (LOCK_TIMEOUT, VISIBLE_WORKSPACES, WORKSPACE_TABLES, MEMBERSHIPS, WORKSPACES, RUN_EVENTS):
        op.execute(statement)


def downgrade() -> None:
    raise RuntimeError("Destructive downgrade is disabled; restore a verified backup")

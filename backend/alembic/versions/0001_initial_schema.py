"""initial schema

Revision ID: 0001
Revises: 
"""
import sqlalchemy as sa
from sqlalchemy import Text
from sqlalchemy.dialects import postgresql

from alembic import op

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('market_events',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('type', sa.String(length=40), nullable=False),
    sa.Column('influence_coefficient', sa.Numeric(precision=6, scale=3, asdecimal=False), nullable=False),
    sa.CheckConstraint('influence_coefficient > -1', name=op.f('ck_market_events_influence_gt_minus1')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_market_events')),
    sa.UniqueConstraint('name', name=op.f('uq_market_events_name'))
    )
    op.create_table('roles',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=20), nullable=False),
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_roles')),
    sa.UniqueConstraint('code', name=op.f('uq_roles_code'))
    )
    op.create_table('room_types',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('capacity', sa.Integer(), nullable=False),
    sa.Column('base_price', sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=False),
    sa.CheckConstraint('base_price > 0', name=op.f('ck_room_types_base_price_positive')),
    sa.CheckConstraint('capacity > 0', name=op.f('ck_room_types_capacity_positive')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_room_types')),
    sa.UniqueConstraint('name', name=op.f('uq_room_types_name'))
    )
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('login', sa.String(length=50), nullable=False),
    sa.Column('password_hash', sa.String(length=100), nullable=False),
    sa.Column('full_name', sa.String(length=150), nullable=False),
    sa.Column('email', sa.String(length=150), nullable=True),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('role_id', sa.Integer(), nullable=False),
    sa.Column('group_id', sa.Integer(), nullable=True),
    sa.Column('failed_attempts', sa.Integer(), nullable=False),
    sa.Column('locked_until', sa.DateTime(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("status IN ('active','blocked')", name=op.f('ck_users_status_valid')),
    sa.ForeignKeyConstraint(['role_id'], ['roles.id'], name=op.f('fk_users_role_id_roles'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('login', name=op.f('uq_users_login'))
    )
    op.create_table('audit_log',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('action', sa.String(length=60), nullable=False),
    sa.Column('entity_type', sa.String(length=40), nullable=True),
    sa.Column('entity_id', sa.Integer(), nullable=True),
    sa.Column('details', sa.JSON().with_variant(postgresql.JSONB(astext_type=Text()), 'postgresql'), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_audit_log_user_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_log'))
    )
    with op.batch_alter_table('audit_log', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_audit_log_action'), ['action'], unique=False)
        batch_op.create_index(batch_op.f('ix_audit_log_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_audit_log_user_id'), ['user_id'], unique=False)

    op.create_table('datasets',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=150), nullable=False),
    sa.Column('uploader_id', sa.Integer(), nullable=False),
    sa.Column('upload_date', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('status', sa.String(length=12), nullable=False),
    sa.Column('row_count', sa.Integer(), nullable=False),
    sa.Column('error_report', sa.JSON().with_variant(postgresql.JSONB(astext_type=Text()), 'postgresql'), nullable=True),
    sa.CheckConstraint("status IN ('validated','rejected')", name=op.f('ck_datasets_status_valid')),
    sa.ForeignKeyConstraint(['uploader_id'], ['users.id'], name=op.f('fk_datasets_uploader_id_users'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_datasets'))
    )
    op.create_table('groups',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('teacher_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['teacher_id'], ['users.id'], name=op.f('fk_groups_teacher_id_users'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_groups')),
    sa.UniqueConstraint('name', name=op.f('uq_groups_name'))
    )
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.create_foreign_key(
            'fk_users_group_id_groups', 'groups', ['group_id'], ['id'], ondelete='SET NULL'
        )

    op.create_table('refresh_tokens',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('expires_at', sa.DateTime(), nullable=False),
    sa.Column('revoked_at', sa.DateTime(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_refresh_tokens_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_refresh_tokens')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_refresh_tokens_token_hash'))
    )
    with op.batch_alter_table('refresh_tokens', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_refresh_tokens_user_id'), ['user_id'], unique=False)

    op.create_table('scenarios',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=150), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('period_start', sa.Date(), nullable=False),
    sa.Column('period_end', sa.Date(), nullable=False),
    sa.Column('author_id', sa.Integer(), nullable=False),
    sa.Column('competitor_params', sa.JSON().with_variant(postgresql.JSONB(astext_type=Text()), 'postgresql'), nullable=True),
    sa.Column('base_market_index', sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=True),
    sa.CheckConstraint('period_start <= period_end', name=op.f('ck_scenarios_period_valid')),
    sa.ForeignKeyConstraint(['author_id'], ['users.id'], name=op.f('fk_scenarios_author_id_users'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_scenarios'))
    )
    op.create_table('historical_bookings',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('dataset_id', sa.Integer(), nullable=False),
    sa.Column('checkin_date', sa.Date(), nullable=False),
    sa.Column('booking_depth', sa.Integer(), nullable=False),
    sa.Column('price', sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=False),
    sa.Column('stay_length', sa.Integer(), nullable=False),
    sa.Column('is_cancelled', sa.Boolean(), nullable=False),
    sa.CheckConstraint('booking_depth >= 0', name=op.f('ck_historical_bookings_depth_non_negative')),
    sa.CheckConstraint('price > 0', name=op.f('ck_historical_bookings_price_positive')),
    sa.CheckConstraint('stay_length >= 1', name=op.f('ck_historical_bookings_stay_positive')),
    sa.ForeignKeyConstraint(['dataset_id'], ['datasets.id'], name=op.f('fk_historical_bookings_dataset_id_datasets'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_historical_bookings'))
    )
    with op.batch_alter_table('historical_bookings', schema=None) as batch_op:
        batch_op.create_index('ix_hist_dataset_checkin', ['dataset_id', 'checkin_date'], unique=False)

    op.create_table('models',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('version', sa.String(length=30), nullable=False),
    sa.Column('algorithm', sa.String(length=40), nullable=False),
    sa.Column('dataset_id', sa.Integer(), nullable=False),
    sa.Column('train_date', sa.DateTime(), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('status', sa.String(length=12), nullable=False),
    sa.Column('artifact_path', sa.String(length=300), nullable=True),
    sa.Column('artifact_sha256', sa.String(length=64), nullable=True),
    sa.Column('feature_schema', sa.JSON().with_variant(postgresql.JSONB(astext_type=Text()), 'postgresql'), nullable=True),
    sa.Column('hyperparams', sa.JSON().with_variant(postgresql.JSONB(astext_type=Text()), 'postgresql'), nullable=True),
    sa.CheckConstraint("status IN ('training','trained','failed','cancelled','retired')", name=op.f('ck_models_status_valid')),
    sa.CheckConstraint('artifact_sha256 IS NULL OR length(artifact_sha256) = 64', name=op.f('ck_models_sha256_length')),
    sa.ForeignKeyConstraint(['dataset_id'], ['datasets.id'], name=op.f('fk_models_dataset_id_datasets'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_models')),
    sa.UniqueConstraint('version', name=op.f('uq_models_version'))
    )
    with op.batch_alter_table('models', schema=None) as batch_op:
        batch_op.create_index('uq_models_single_active', ['is_active'], unique=True, postgresql_where=sa.text('is_active'), sqlite_where=sa.text('is_active = 1'))

    op.create_table('scenario_assignments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('scenario_id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('group_id', sa.Integer(), nullable=True),
    sa.Column('deadline', sa.Date(), nullable=True),
    sa.CheckConstraint('(user_id IS NOT NULL AND group_id IS NULL) OR (user_id IS NULL AND group_id IS NOT NULL)', name=op.f('ck_scenario_assignments_single_target')),
    sa.ForeignKeyConstraint(['group_id'], ['groups.id'], name=op.f('fk_scenario_assignments_group_id_groups'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['scenario_id'], ['scenarios.id'], name=op.f('fk_scenario_assignments_scenario_id_scenarios'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_scenario_assignments_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_scenario_assignments')),
    sa.UniqueConstraint('scenario_id', 'group_id', name='uq_assignment_group'),
    sa.UniqueConstraint('scenario_id', 'user_id', name='uq_assignment_user')
    )
    with op.batch_alter_table('scenario_assignments', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_scenario_assignments_scenario_id'), ['scenario_id'], unique=False)

    op.create_table('scenario_events',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('scenario_id', sa.Integer(), nullable=False),
    sa.Column('event_id', sa.Integer(), nullable=False),
    sa.Column('date_start', sa.Date(), nullable=False),
    sa.Column('date_end', sa.Date(), nullable=False),
    sa.CheckConstraint('date_start <= date_end', name=op.f('ck_scenario_events_dates_valid')),
    sa.ForeignKeyConstraint(['event_id'], ['market_events.id'], name=op.f('fk_scenario_events_event_id_market_events'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['scenario_id'], ['scenarios.id'], name=op.f('fk_scenario_events_scenario_id_scenarios'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_scenario_events'))
    )
    with op.batch_alter_table('scenario_events', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_scenario_events_scenario_id'), ['scenario_id'], unique=False)

    op.create_table('sessions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('student_id', sa.Integer(), nullable=False),
    sa.Column('scenario_id', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(length=12), nullable=False),
    sa.Column('current_date', sa.Date(), nullable=False),
    sa.Column('capital', sa.Numeric(precision=14, scale=2, asdecimal=False), nullable=False),
    sa.Column('initial_capital', sa.Numeric(precision=14, scale=2, asdecimal=False), nullable=False),
    sa.Column('rng_seed', sa.Integer(), nullable=False),
    sa.CheckConstraint("status IN ('setup','active','completed')", name=op.f('ck_sessions_status_valid')),
    sa.ForeignKeyConstraint(['scenario_id'], ['scenarios.id'], name=op.f('fk_sessions_scenario_id_scenarios'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['student_id'], ['users.id'], name=op.f('fk_sessions_student_id_users'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_sessions')),
    sa.UniqueConstraint('student_id', 'scenario_id', name='uq_session_student_scenario')
    )
    with op.batch_alter_table('sessions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_sessions_scenario_id'), ['scenario_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_sessions_student_id'), ['student_id'], unique=False)

    op.create_table('feature_importance',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('model_id', sa.Integer(), nullable=False),
    sa.Column('feature_name', sa.String(length=60), nullable=False),
    sa.Column('importance_value', sa.Numeric(precision=12, scale=6, asdecimal=False), nullable=False),
    sa.ForeignKeyConstraint(['model_id'], ['models.id'], name=op.f('fk_feature_importance_model_id_models'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_feature_importance'))
    )
    with op.batch_alter_table('feature_importance', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_feature_importance_model_id'), ['model_id'], unique=False)

    op.create_table('forecasts',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('model_id', sa.Integer(), nullable=False),
    sa.Column('session_id', sa.Integer(), nullable=False),
    sa.Column('room_type_id', sa.Integer(), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('price_input', sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=False),
    sa.Column('expected_demand', sa.Numeric(precision=10, scale=3, asdecimal=False), nullable=False),
    sa.ForeignKeyConstraint(['model_id'], ['models.id'], name=op.f('fk_forecasts_model_id_models'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['room_type_id'], ['room_types.id'], name=op.f('fk_forecasts_room_type_id_room_types'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['session_id'], ['sessions.id'], name=op.f('fk_forecasts_session_id_sessions'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_forecasts'))
    )
    with op.batch_alter_table('forecasts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_forecasts_model_id'), ['model_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_forecasts_session_id'), ['session_id'], unique=False)

    op.create_table('jobs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('type', sa.String(length=20), nullable=False),
    sa.Column('status', sa.String(length=12), nullable=False),
    sa.Column('created_by', sa.Integer(), nullable=False),
    sa.Column('dataset_id', sa.Integer(), nullable=True),
    sa.Column('model_id', sa.Integer(), nullable=True),
    sa.Column('attempt', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('started_at', sa.DateTime(), nullable=True),
    sa.Column('finished_at', sa.DateTime(), nullable=True),
    sa.Column('error_code', sa.String(length=60), nullable=True),
    sa.Column('error_message', sa.Text(), nullable=True),
    sa.CheckConstraint("status IN ('queued','running','completed','failed','cancelled')", name=op.f('ck_jobs_status_valid')),
    sa.CheckConstraint("type IN ('train')", name=op.f('ck_jobs_type_valid')),
    sa.CheckConstraint('attempt >= 0', name=op.f('ck_jobs_attempt_non_negative')),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_jobs_created_by_users'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['dataset_id'], ['datasets.id'], name=op.f('fk_jobs_dataset_id_datasets'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['model_id'], ['models.id'], name=op.f('fk_jobs_model_id_models'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_jobs'))
    )
    with op.batch_alter_table('jobs', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_jobs_status'), ['status'], unique=False)

    op.create_table('model_metrics',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('model_id', sa.Integer(), nullable=False),
    sa.Column('mae', sa.Numeric(precision=12, scale=4, asdecimal=False), nullable=False),
    sa.Column('rmse', sa.Numeric(precision=12, scale=4, asdecimal=False), nullable=False),
    sa.Column('calc_date', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['model_id'], ['models.id'], name=op.f('fk_model_metrics_model_id_models'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_model_metrics'))
    )
    with op.batch_alter_table('model_metrics', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_model_metrics_model_id'), ['model_id'], unique=False)

    op.create_table('price_constraints',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('session_id', sa.Integer(), nullable=False),
    sa.Column('room_type_id', sa.Integer(), nullable=False),
    sa.Column('min_los', sa.Integer(), nullable=False),
    sa.Column('price_floor', sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=False),
    sa.Column('price_ceiling', sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=False),
    sa.CheckConstraint('min_los >= 1', name=op.f('ck_price_constraints_min_los_valid')),
    sa.CheckConstraint('price_floor > 0 AND price_floor <= price_ceiling', name=op.f('ck_price_constraints_bounds_valid')),
    sa.ForeignKeyConstraint(['room_type_id'], ['room_types.id'], name=op.f('fk_price_constraints_room_type_id_room_types'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['session_id'], ['sessions.id'], name=op.f('fk_price_constraints_session_id_sessions'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_price_constraints')),
    sa.UniqueConstraint('session_id', 'room_type_id', name='uq_constraint_room')
    )
    with op.batch_alter_table('price_constraints', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_price_constraints_session_id'), ['session_id'], unique=False)

    op.create_table('prices',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('session_id', sa.Integer(), nullable=False),
    sa.Column('room_type_id', sa.Integer(), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('price', sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=False),
    sa.CheckConstraint('price > 0', name=op.f('ck_prices_price_positive')),
    sa.ForeignKeyConstraint(['room_type_id'], ['room_types.id'], name=op.f('fk_prices_room_type_id_room_types'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['session_id'], ['sessions.id'], name=op.f('fk_prices_session_id_sessions'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_prices')),
    sa.UniqueConstraint('session_id', 'room_type_id', 'date', name='uq_price_day')
    )
    with op.batch_alter_table('prices', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_prices_session_id'), ['session_id'], unique=False)

    op.create_table('session_rooms',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('session_id', sa.Integer(), nullable=False),
    sa.Column('room_type_id', sa.Integer(), nullable=False),
    sa.Column('quantity', sa.Integer(), nullable=False),
    sa.Column('fixed_cost', sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=False),
    sa.Column('variable_cost', sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=False),
    sa.CheckConstraint('fixed_cost >= 0 AND variable_cost >= 0', name=op.f('ck_session_rooms_costs_non_negative')),
    sa.CheckConstraint('quantity > 0', name=op.f('ck_session_rooms_quantity_positive')),
    sa.ForeignKeyConstraint(['room_type_id'], ['room_types.id'], name=op.f('fk_session_rooms_room_type_id_room_types'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['session_id'], ['sessions.id'], name=op.f('fk_session_rooms_session_id_sessions'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_session_rooms')),
    sa.UniqueConstraint('session_id', 'room_type_id', name='uq_session_room')
    )
    with op.batch_alter_table('session_rooms', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_session_rooms_session_id'), ['session_id'], unique=False)

    op.create_table('step_results',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('session_id', sa.Integer(), nullable=False),
    sa.Column('room_type_id', sa.Integer(), nullable=False),
    sa.Column('model_id', sa.Integer(), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('price', sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=False),
    sa.Column('bookings', sa.Integer(), nullable=False),
    sa.Column('capacity', sa.Integer(), nullable=False),
    sa.Column('forecast_demand', sa.Numeric(precision=10, scale=3, asdecimal=False), nullable=False),
    sa.Column('occupancy', sa.Numeric(precision=8, scale=4, asdecimal=False), nullable=False),
    sa.Column('revenue', sa.Numeric(precision=14, scale=2, asdecimal=False), nullable=False),
    sa.Column('adr', sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=False),
    sa.Column('revpar', sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=False),
    sa.Column('profit', sa.Numeric(precision=14, scale=2, asdecimal=False), nullable=False),
    sa.ForeignKeyConstraint(['model_id'], ['models.id'], name=op.f('fk_step_results_model_id_models'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['room_type_id'], ['room_types.id'], name=op.f('fk_step_results_room_type_id_room_types'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['session_id'], ['sessions.id'], name=op.f('fk_step_results_session_id_sessions'), ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_step_results')),
    sa.UniqueConstraint('session_id', 'room_type_id', 'date', name='uq_step_day')
    )
    with op.batch_alter_table('step_results', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_step_results_model_id'), ['model_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_step_results_session_id'), ['session_id'], unique=False)
    roles = sa.table('roles', sa.column('code', sa.String), sa.column('name', sa.String))
    op.bulk_insert(roles, [
        {'code': 'student', 'name': 'Ученик'},
        {'code': 'teacher', 'name': 'Преподаватель'},
        {'code': 'analyst', 'name': 'Аналитик'},
    ])


def downgrade() -> None:
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_constraint('fk_users_group_id_groups', type_='foreignkey')

    with op.batch_alter_table('step_results', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_step_results_session_id'))
        batch_op.drop_index(batch_op.f('ix_step_results_model_id'))

    op.drop_table('step_results')
    with op.batch_alter_table('session_rooms', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_session_rooms_session_id'))

    op.drop_table('session_rooms')
    with op.batch_alter_table('prices', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_prices_session_id'))

    op.drop_table('prices')
    with op.batch_alter_table('price_constraints', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_price_constraints_session_id'))

    op.drop_table('price_constraints')
    with op.batch_alter_table('model_metrics', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_model_metrics_model_id'))

    op.drop_table('model_metrics')
    with op.batch_alter_table('jobs', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_jobs_status'))

    op.drop_table('jobs')
    with op.batch_alter_table('forecasts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_forecasts_session_id'))
        batch_op.drop_index(batch_op.f('ix_forecasts_model_id'))

    op.drop_table('forecasts')
    with op.batch_alter_table('feature_importance', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_feature_importance_model_id'))

    op.drop_table('feature_importance')
    with op.batch_alter_table('sessions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_sessions_student_id'))
        batch_op.drop_index(batch_op.f('ix_sessions_scenario_id'))

    op.drop_table('sessions')
    with op.batch_alter_table('scenario_events', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_scenario_events_scenario_id'))

    op.drop_table('scenario_events')
    with op.batch_alter_table('scenario_assignments', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_scenario_assignments_scenario_id'))

    op.drop_table('scenario_assignments')
    with op.batch_alter_table('models', schema=None) as batch_op:
        batch_op.drop_index('uq_models_single_active', postgresql_where=sa.text('is_active'), sqlite_where=sa.text('is_active = 1'))

    op.drop_table('models')
    with op.batch_alter_table('historical_bookings', schema=None) as batch_op:
        batch_op.drop_index('ix_hist_dataset_checkin')

    op.drop_table('historical_bookings')
    op.drop_table('scenarios')
    with op.batch_alter_table('refresh_tokens', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_refresh_tokens_user_id'))

    op.drop_table('refresh_tokens')
    op.drop_table('groups')
    op.drop_table('datasets')
    with op.batch_alter_table('audit_log', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_audit_log_user_id'))
        batch_op.drop_index(batch_op.f('ix_audit_log_created_at'))
        batch_op.drop_index(batch_op.f('ix_audit_log_action'))

    op.drop_table('audit_log')
    op.drop_table('users')
    op.drop_table('room_types')
    op.drop_table('roles')
    op.drop_table('market_events')

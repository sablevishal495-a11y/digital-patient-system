"""Foundation: hospitals, staff, patients, sessions, audit log, row-level security.

Later phases add their own tables in their own migrations.

Revision ID: 0001
Revises:
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TIMESTAMPS = """
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
"""

FUNCTIONS = """
CREATE FUNCTION app_hospital_id() RETURNS uuid
LANGUAGE sql STABLE SET search_path = pg_catalog AS
$$ SELECT nullif(current_setting('app.hospital_id', true), '')::uuid $$;

CREATE FUNCTION set_updated_at() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog AS
$$ BEGIN NEW.updated_at := now(); RETURN NEW; END $$;

CREATE FUNCTION refuse_audit_change() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog AS
$$ BEGIN RAISE EXCEPTION 'audit_logs is append-only' USING ERRCODE = '42501'; END $$;
"""

TABLES = f"""
CREATE TABLE hospitals (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    code text NOT NULL,
    name text NOT NULL,
    {TIMESTAMPS},
    CONSTRAINT uq_hospitals_code UNIQUE (code),
    CONSTRAINT ck_hospitals_code CHECK (code ~ '^[A-Z0-9_]{{2,32}}$')
);

CREATE TABLE departments (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    hospital_id uuid NOT NULL,
    name text NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    {TIMESTAMPS},
    CONSTRAINT fk_departments_hospital FOREIGN KEY (hospital_id) REFERENCES hospitals (id),
    CONSTRAINT uq_departments_hospital_name UNIQUE (hospital_id, name),
    CONSTRAINT uq_departments_hospital_id UNIQUE (hospital_id, id)
);

CREATE TABLE wards (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    hospital_id uuid NOT NULL,
    name text NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    {TIMESTAMPS},
    CONSTRAINT fk_wards_hospital FOREIGN KEY (hospital_id) REFERENCES hospitals (id),
    CONSTRAINT uq_wards_hospital_name UNIQUE (hospital_id, name),
    CONSTRAINT uq_wards_hospital_id UNIQUE (hospital_id, id)
);

CREATE TABLE beds (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    hospital_id uuid NOT NULL,
    ward_id uuid NOT NULL,
    label text NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    {TIMESTAMPS},
    CONSTRAINT fk_beds_ward FOREIGN KEY (hospital_id, ward_id) REFERENCES wards (hospital_id, id),
    CONSTRAINT uq_beds_ward_label UNIQUE (hospital_id, ward_id, label)
);

CREATE TABLE users (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    hospital_id uuid NOT NULL,
    username text NOT NULL,
    display_name text NOT NULL,
    password_hash text NOT NULL,
    totp_secret_encrypted bytea,
    totp_confirmed_at timestamptz,
    totp_last_step bigint,
    failed_login_count integer NOT NULL DEFAULT 0,
    locked_until timestamptz,
    is_active boolean NOT NULL DEFAULT true,
    {TIMESTAMPS},
    CONSTRAINT fk_users_hospital FOREIGN KEY (hospital_id) REFERENCES hospitals (id),
    CONSTRAINT uq_users_hospital_username UNIQUE (hospital_id, username),
    CONSTRAINT uq_users_hospital_id UNIQUE (hospital_id, id),
    CONSTRAINT ck_users_username CHECK (username ~ '^[a-z0-9._-]{{3,64}}$'),
    CONSTRAINT ck_users_failed_count CHECK (failed_login_count >= 0),
    CONSTRAINT ck_users_totp CHECK (totp_confirmed_at IS NULL OR totp_secret_encrypted IS NOT NULL)
);

CREATE TABLE user_roles (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    hospital_id uuid NOT NULL,
    user_id uuid NOT NULL,
    role text NOT NULL,
    {TIMESTAMPS},
    CONSTRAINT fk_user_roles_user FOREIGN KEY (hospital_id, user_id)
        REFERENCES users (hospital_id, id),
    CONSTRAINT uq_user_roles_user_role UNIQUE (hospital_id, user_id, role),
    CONSTRAINT ck_user_roles_role CHECK (role IN
        ('ward_boy', 'records_operator', 'doctor', 'nurse', 'medical_store', 'admin'))
);

CREATE TABLE staff_assignments (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    hospital_id uuid NOT NULL,
    user_id uuid NOT NULL,
    department_id uuid,
    ward_id uuid,
    {TIMESTAMPS},
    CONSTRAINT fk_staff_assignments_user FOREIGN KEY (hospital_id, user_id)
        REFERENCES users (hospital_id, id),
    CONSTRAINT fk_staff_assignments_department FOREIGN KEY (hospital_id, department_id)
        REFERENCES departments (hospital_id, id),
    CONSTRAINT fk_staff_assignments_ward FOREIGN KEY (hospital_id, ward_id)
        REFERENCES wards (hospital_id, id),
    CONSTRAINT uq_staff_assignments_department UNIQUE (hospital_id, user_id, department_id),
    CONSTRAINT uq_staff_assignments_ward UNIQUE (hospital_id, user_id, ward_id),
    CONSTRAINT ck_staff_assignments_one_place CHECK (num_nonnulls(department_id, ward_id) = 1)
);

CREATE TABLE patients (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    hospital_id uuid NOT NULL,
    public_id text NOT NULL,
    full_name text NOT NULL,
    date_of_birth date,
    estimated_age_years smallint,
    estimated_age_recorded_on date,
    sex text NOT NULL,
    phone text,
    address text,
    guardian_name text,
    preferred_language text NOT NULL DEFAULT 'en',
    abha_number text,
    abha_address text,
    merged_into_id uuid,
    {TIMESTAMPS},
    CONSTRAINT fk_patients_hospital FOREIGN KEY (hospital_id) REFERENCES hospitals (id),
    CONSTRAINT uq_patients_hospital_public_id UNIQUE (hospital_id, public_id),
    CONSTRAINT uq_patients_hospital_id UNIQUE (hospital_id, id),
    CONSTRAINT fk_patients_merged_into FOREIGN KEY (hospital_id, merged_into_id)
        REFERENCES patients (hospital_id, id),
    CONSTRAINT ck_patients_public_id CHECK (public_id ~ '^P-[0-9]{{6,}}$'),
    CONSTRAINT ck_patients_sex CHECK (sex IN ('female', 'male', 'other', 'unknown')),
    CONSTRAINT ck_patients_phone CHECK (phone ~ '^\\+91[0-9]{{10}}$'),
    CONSTRAINT ck_patients_language CHECK (preferred_language IN ('en', 'hi', 'mr')),
    CONSTRAINT ck_patients_age CHECK (
        date_of_birth IS NOT NULL
        OR (estimated_age_years BETWEEN 0 AND 130 AND estimated_age_recorded_on IS NOT NULL)),
    CONSTRAINT ck_patients_not_merged_into_self CHECK (merged_into_id <> id)
);
CREATE INDEX ix_patients_hospital_phone ON patients (hospital_id, phone);

CREATE TABLE patient_accounts (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    hospital_id uuid NOT NULL,
    patient_id uuid NOT NULL,
    pin_hash text NOT NULL,
    pin_set_at timestamptz NOT NULL DEFAULT now(),
    pin_set_by uuid,
    failed_pin_count integer NOT NULL DEFAULT 0,
    last_failed_at timestamptz,
    locked_until timestamptz,
    is_active boolean NOT NULL DEFAULT true,
    {TIMESTAMPS},
    CONSTRAINT fk_patient_accounts_patient FOREIGN KEY (hospital_id, patient_id)
        REFERENCES patients (hospital_id, id),
    CONSTRAINT fk_patient_accounts_pin_set_by FOREIGN KEY (hospital_id, pin_set_by)
        REFERENCES users (hospital_id, id),
    CONSTRAINT uq_patient_accounts_patient UNIQUE (hospital_id, patient_id),
    CONSTRAINT uq_patient_accounts_hospital_id UNIQUE (hospital_id, id),
    CONSTRAINT ck_patient_accounts_failed_count CHECK (failed_pin_count >= 0)
);

CREATE TABLE sessions (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    hospital_id uuid NOT NULL,
    user_id uuid,
    patient_account_id uuid,
    token_hash bytea NOT NULL,
    active_role text,
    last_activity_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    locked_at timestamptz,
    revoked_at timestamptz,
    revoked_reason text,
    ip inet,
    device text,
    {TIMESTAMPS},
    CONSTRAINT fk_sessions_user FOREIGN KEY (hospital_id, user_id)
        REFERENCES users (hospital_id, id),
    CONSTRAINT fk_sessions_patient_account FOREIGN KEY (hospital_id, patient_account_id)
        REFERENCES patient_accounts (hospital_id, id),
    CONSTRAINT uq_sessions_token_hash UNIQUE (token_hash),
    CONSTRAINT ck_sessions_one_owner CHECK (num_nonnulls(user_id, patient_account_id) = 1),
    CONSTRAINT ck_sessions_role CHECK (active_role IS NULL OR
        (patient_account_id IS NOT NULL) = (active_role = 'patient'))
);
CREATE INDEX ix_sessions_hospital_user ON sessions (hospital_id, user_id);

CREATE TABLE audit_logs (
    id uuid PRIMARY KEY DEFAULT uuidv7(),
    hospital_id uuid NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT now(),
    actor_type text NOT NULL,
    actor_user_id uuid,
    actor_patient_id uuid,
    active_role text,
    action text NOT NULL,
    outcome text NOT NULL,
    resource_type text,
    resource_id text,
    patient_id uuid,
    reason text,
    ip inet,
    device text,
    request_id text,
    CONSTRAINT fk_audit_logs_hospital FOREIGN KEY (hospital_id) REFERENCES hospitals (id),
    CONSTRAINT fk_audit_logs_actor_user FOREIGN KEY (hospital_id, actor_user_id)
        REFERENCES users (hospital_id, id),
    CONSTRAINT fk_audit_logs_actor_patient FOREIGN KEY (hospital_id, actor_patient_id)
        REFERENCES patients (hospital_id, id),
    CONSTRAINT fk_audit_logs_patient FOREIGN KEY (hospital_id, patient_id)
        REFERENCES patients (hospital_id, id),
    CONSTRAINT ck_audit_logs_actor_type CHECK (actor_type IN
        ('staff', 'patient', 'system', 'anonymous')),
    CONSTRAINT ck_audit_logs_outcome CHECK (outcome IN ('success', 'failure', 'denied'))
);
CREATE INDEX ix_audit_logs_hospital_id ON audit_logs (hospital_id, id DESC);
CREATE INDEX ix_audit_logs_hospital_patient ON audit_logs (hospital_id, patient_id, id DESC);
CREATE TRIGGER audit_logs_append_only BEFORE UPDATE OR DELETE ON audit_logs
    FOR EACH ROW EXECUTE FUNCTION refuse_audit_change();
CREATE TRIGGER audit_logs_no_truncate BEFORE TRUNCATE ON audit_logs
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_audit_change();
"""

HOSPITAL_OWNED = [
    "departments",
    "wards",
    "beds",
    "users",
    "user_roles",
    "staff_assignments",
    "patients",
    "patient_accounts",
    "sessions",
    "audit_logs",
]

# The least the running app needs today. Each phase grants what its own features need.
GRANTS = """
GRANT SELECT ON hospitals, departments, wards, beds, user_roles, staff_assignments, patients
    TO dprs_app;
GRANT SELECT, UPDATE (password_hash, totp_secret_encrypted, totp_confirmed_at, totp_last_step,
    failed_login_count, locked_until) ON users TO dprs_app;
GRANT SELECT, UPDATE (failed_pin_count, last_failed_at, locked_until) ON patient_accounts
    TO dprs_app;
GRANT SELECT, INSERT, UPDATE ON sessions TO dprs_app;
GRANT SELECT, INSERT ON audit_logs TO dprs_app;
"""


def upgrade() -> None:
    op.execute(FUNCTIONS)
    op.execute(TABLES)

    op.execute("ALTER TABLE hospitals ENABLE ROW LEVEL SECURITY")
    # The login page knows the hospital's code but not its ID, so one row may be found by code.
    op.execute(
        """CREATE POLICY own_hospital ON hospitals FOR SELECT TO dprs_app
           USING (id = app_hospital_id() OR code = current_setting('app.hospital_code', true))"""
    )
    for table in HOSPITAL_OWNED:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"""CREATE POLICY own_hospital ON {table} TO dprs_app
                USING (hospital_id = app_hospital_id())
                WITH CHECK (hospital_id = app_hospital_id())"""
        )
    for table in ["hospitals", *[t for t in HOSPITAL_OWNED if t != "audit_logs"]]:
        op.execute(
            f"""CREATE TRIGGER {table}_set_updated_at BEFORE UPDATE ON {table}
                FOR EACH ROW EXECUTE FUNCTION set_updated_at()"""
        )
    op.execute(GRANTS)


def downgrade() -> None:
    op.execute("DROP TABLE audit_logs, sessions, patient_accounts, patients CASCADE")
    op.execute("DROP TABLE staff_assignments, user_roles, users, beds, wards, departments CASCADE")
    op.execute("DROP TABLE hospitals CASCADE")
    op.execute("DROP FUNCTION refuse_audit_change(), set_updated_at(), app_hospital_id()")

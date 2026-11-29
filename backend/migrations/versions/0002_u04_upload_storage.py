"""U04 upload metadata, explicit pending parsing and durable file deletions."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def guard(pending: bool) -> None:
    initialization = (
        """
        IF OLD.original_cdm IS NULL THEN
          IF NEW.revision <> 1 THEN
            RAISE EXCEPTION 'Pending document revision' USING ERRCODE = '23514';
          END IF;
          IF NEW.original_cdm IS NOT NULL AND NEW.working_cdm IS DISTINCT FROM NEW.original_cdm THEN
            RAISE EXCEPTION 'Initial working document must match original' USING ERRCODE = '23514';
          END IF;
          RETURN NEW;
        END IF;
    """
        if pending
        else ""
    )
    extra = ", NEW.upload_metadata" if pending else ""
    old_extra = ", OLD.upload_metadata" if pending else ""
    op.execute(f"""
        CREATE OR REPLACE FUNCTION u02_guard_resume() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF ROW(NEW.id, NEW.session_id, NEW.source_format, NEW.storage_key, NEW.created_at{extra})
             IS DISTINCT FROM ROW(OLD.id, OLD.session_id, OLD.source_format, OLD.storage_key,
                                   OLD.created_at{old_extra}) THEN
            RAISE EXCEPTION 'Immutable resume source' USING ERRCODE = '23514';
          END IF;
          {initialization}
          IF ROW(NEW.original_cdm, NEW.protected_hash) IS DISTINCT FROM
             ROW(OLD.original_cdm, OLD.protected_hash) THEN
            RAISE EXCEPTION 'Immutable resume snapshot' USING ERRCODE = '23514';
          END IF;
          IF (NEW.working_cdm IS DISTINCT FROM OLD.working_cdm OR NEW.revision <> OLD.revision)
             AND NEW.revision <> OLD.revision + 1 THEN
            RAISE EXCEPTION 'Invalid document revision' USING ERRCODE = '23514';
          END IF;
          RETURN NEW;
        END $$
    """)


def upgrade() -> None:
    op.add_column("sessions", sa.Column("selected_jd_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_sessions_selected_jd_id_job_descriptions",
        "sessions",
        "job_descriptions",
        ["selected_jd_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.execute("""CREATE FUNCTION u04_guard_selected_jd() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE owner uuid; source text;
        BEGIN
          IF NEW.selected_jd_id IS NOT NULL THEN
            SELECT session_id, source_type INTO owner, source FROM job_descriptions
              WHERE id = NEW.selected_jd_id FOR KEY SHARE;
            IF NOT FOUND OR (source <> 'demo' AND owner IS DISTINCT FROM NEW.id) THEN
              RAISE EXCEPTION 'Invalid selected JD ownership' USING ERRCODE = '23503';
            END IF;
          END IF;
          RETURN NEW;
        END $$""")
    op.execute(
        "CREATE TRIGGER guard_selected_jd BEFORE INSERT OR UPDATE ON sessions "
        "FOR EACH ROW EXECUTE FUNCTION u04_guard_selected_jd()"
    )
    op.add_column(
        "resumes", sa.Column("upload_metadata", JSONB(), server_default="{}", nullable=False)
    )
    for name in ["original_cdm", "working_cdm", "protected_hash"]:
        op.alter_column("resumes", name, nullable=True)
    op.create_check_constraint(
        op.f("ck_resumes_parse_state"),
        "resumes",
        "(original_cdm IS NULL AND working_cdm IS NULL "
        "AND protected_hash IS NULL AND revision = 1) OR "
        "(original_cdm IS NOT NULL AND working_cdm IS NOT NULL AND protected_hash IS NOT NULL)",
    )
    op.create_table(
        "pending_file_deletions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pending_file_deletions")),
        sa.UniqueConstraint("storage_key", name=op.f("uq_pending_file_deletions_storage_key")),
    )
    guard(True)


def downgrade() -> None:
    op.execute("""DO $$ BEGIN IF EXISTS (SELECT 1 FROM resumes WHERE original_cdm IS NULL)
        THEN RAISE EXCEPTION 'Remove pending uploads before downgrade'; END IF; END $$""")
    guard(False)
    op.execute("DROP TRIGGER guard_selected_jd ON sessions")
    op.execute("DROP FUNCTION u04_guard_selected_jd()")
    op.drop_constraint(
        "fk_sessions_selected_jd_id_job_descriptions", "sessions", type_="foreignkey"
    )
    op.drop_column("sessions", "selected_jd_id")
    op.drop_table("pending_file_deletions")
    op.drop_constraint(op.f("ck_resumes_parse_state"), "resumes", type_="check")
    for name in ["original_cdm", "working_cdm", "protected_hash"]:
        op.alter_column("resumes", name, nullable=False)
    op.drop_column("resumes", "upload_metadata")

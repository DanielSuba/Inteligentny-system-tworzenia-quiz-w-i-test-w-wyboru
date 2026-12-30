"""badania

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-22 12:34:52.499027
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# etap 6: wywolania modelu (G1), skrot promptu (G2), eksperymenty, sedzia, ocena czlowieka
def upgrade() -> None:
    op.create_table(
        "experiments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=1000), nullable=False),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("activity", sa.String(length=10), nullable=False),
        sa.Column("error", sa.String(length=300), nullable=True),
        sa.Column("judges", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("sample", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("resample", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("run_token", sa.Uuid(), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_experiments_owner_id"), "experiments", ["owner_id"], unique=False)
    op.create_table(
        "control_questions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("experiment_id", sa.Uuid(), nullable=False),
        sa.Column("error_type", sa.String(length=16), nullable=False),
        sa.Column("note", sa.String(length=300), nullable=False),
        sa.Column("parsed", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("chunk_id", sa.Uuid(), nullable=True),
        sa.Column("topic", sa.String(length=300), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["chunk_id"], ["source_chunks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["experiment_id"], ["experiments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_control_questions_experiment_id"), "control_questions", ["experiment_id"], unique=False
    )
    op.create_table(
        "experiment_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("experiment_id", sa.Uuid(), nullable=False),
        sa.Column("generation_job_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("source_key", sa.String(length=8), nullable=False),
        sa.Column("repetition", sa.SmallInteger(), nullable=False),
        sa.Column("superseded", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["experiment_id"], ["experiments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["generation_job_id"], ["generation_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("generation_job_id"),
    )
    op.create_index(
        op.f("ix_experiment_runs_experiment_id"), "experiment_runs", ["experiment_id"], unique=False
    )
    op.create_table(
        "generation_calls",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("idx", sa.Integer(), nullable=False),
        sa.Column("chunk_id", sa.Uuid(), nullable=True),
        sa.Column("step", sa.String(length=12), nullable=False),
        sa.Column("round", sa.Integer(), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=10), nullable=False),
        sa.Column("provider", sa.String(length=16), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("actual_provider", sa.String(length=60), nullable=True),
        sa.Column("prompt_hash", sa.String(length=64), nullable=False),
        sa.Column("temperature", sa.Float(), nullable=True),
        sa.Column("avoid", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("tokens_in", sa.Integer(), nullable=False),
        sa.Column("tokens_out", sa.Integer(), nullable=False),
        sa.Column("tokens_estimated", sa.Boolean(), nullable=False),
        sa.Column("cost_usd", sa.Float(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("finish_reason", sa.String(length=30), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["chunk_id"], ["source_chunks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["job_id"], ["generation_jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_generation_calls_job_id"), "generation_calls", ["job_id"], unique=False)
    op.create_index(
        op.f("ix_generation_calls_prompt_hash"), "generation_calls", ["prompt_hash"], unique=False
    )
    op.create_table(
        "human_ratings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("generated_question_id", sa.Uuid(), nullable=False),
        sa.Column("rater_id", sa.Uuid(), nullable=False),
        sa.Column("round", sa.SmallInteger(), nullable=False),
        sa.Column("scores", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("decision", sa.String(length=8), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["generated_question_id"], ["generated_questions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["rater_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("generated_question_id", "rater_id", "round"),
    )
    op.create_index(
        op.f("ix_human_ratings_generated_question_id"),
        "human_ratings",
        ["generated_question_id"],
        unique=False,
    )
    op.create_index(op.f("ix_human_ratings_rater_id"), "human_ratings", ["rater_id"], unique=False)
    op.create_table(
        "judge_evaluations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("generated_question_id", sa.Uuid(), nullable=True),
        sa.Column("control_id", sa.Uuid(), nullable=True),
        sa.Column("judge_provider", sa.String(length=16), nullable=False),
        sa.Column("judge_model", sa.String(length=120), nullable=False),
        sa.Column("actual_provider", sa.String(length=60), nullable=True),
        sa.Column("rubric_version", sa.String(length=20), nullable=False),
        sa.Column("prompt_hash", sa.String(length=64), nullable=False),
        sa.Column("scores", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("tokens_in", sa.Integer(), nullable=False),
        sa.Column("tokens_out", sa.Integer(), nullable=False),
        sa.Column("cost_usd", sa.Float(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("retries", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("num_nonnulls(generated_question_id, control_id) = 1", name="ck_judge_one_target"),
        sa.ForeignKeyConstraint(["control_id"], ["control_questions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["generated_question_id"], ["generated_questions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("control_id", "judge_provider", "judge_model", "rubric_version"),
        sa.UniqueConstraint("generated_question_id", "judge_provider", "judge_model", "rubric_version"),
    )
    op.create_index(
        op.f("ix_judge_evaluations_control_id"), "judge_evaluations", ["control_id"], unique=False
    )
    op.create_index(
        op.f("ix_judge_evaluations_generated_question_id"),
        "judge_evaluations",
        ["generated_question_id"],
        unique=False,
    )
    op.add_column("generated_questions", sa.Column("call_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_generated_questions_call_id",
        "generated_questions",
        "generation_calls",
        ["call_id"],
        ["id"],
        ondelete="SET NULL",
    )
    # raw_output bylo kopia parsed; surowa odpowiedz modelu jest teraz w generation_calls.raw_text
    op.drop_column("generated_questions", "raw_output")
    op.add_column("generation_jobs", sa.Column("prompt_hash", sa.String(length=64), nullable=True))
    op.add_column(
        "generation_jobs", sa.Column("api_failures", sa.Integer(), server_default="0", nullable=False)
    )
    op.alter_column("generation_jobs", "quiz_id", existing_type=sa.UUID(), nullable=True)
    op.add_column("questions", sa.Column("generated_question_id", sa.Uuid(), nullable=True))
    op.create_index(
        op.f("ix_questions_generated_question_id"), "questions", ["generated_question_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_questions_generated_question_id"), table_name="questions")
    op.drop_column("questions", "generated_question_id")
    # zadania eksperymentow nie maja quizu, a stara wersja go wymaga
    op.execute("DELETE FROM generation_jobs WHERE quiz_id IS NULL")
    op.alter_column("generation_jobs", "quiz_id", existing_type=sa.UUID(), nullable=False)
    op.drop_column("generation_jobs", "api_failures")
    op.drop_column("generation_jobs", "prompt_hash")
    op.add_column(
        "generated_questions", sa.Column("raw_output", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )
    op.execute("UPDATE generated_questions SET raw_output = parsed")
    op.alter_column("generated_questions", "raw_output", nullable=False)
    op.drop_constraint("fk_generated_questions_call_id", "generated_questions", type_="foreignkey")
    op.drop_column("generated_questions", "call_id")
    op.drop_index(op.f("ix_judge_evaluations_generated_question_id"), table_name="judge_evaluations")
    op.drop_index(op.f("ix_judge_evaluations_control_id"), table_name="judge_evaluations")
    op.drop_table("judge_evaluations")
    op.drop_index(op.f("ix_human_ratings_rater_id"), table_name="human_ratings")
    op.drop_index(op.f("ix_human_ratings_generated_question_id"), table_name="human_ratings")
    op.drop_table("human_ratings")
    op.drop_index(op.f("ix_generation_calls_prompt_hash"), table_name="generation_calls")
    op.drop_index(op.f("ix_generation_calls_job_id"), table_name="generation_calls")
    op.drop_table("generation_calls")
    op.drop_index(op.f("ix_experiment_runs_experiment_id"), table_name="experiment_runs")
    op.drop_table("experiment_runs")
    op.drop_index(op.f("ix_control_questions_experiment_id"), table_name="control_questions")
    op.drop_table("control_questions")
    op.drop_index(op.f("ix_experiments_owner_id"), table_name="experiments")
    op.drop_table("experiments")

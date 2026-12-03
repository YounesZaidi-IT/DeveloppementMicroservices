"""Création de la table vehicules"""

from alembic import op
import sqlalchemy as sa

revision = "d636aa5b6aa1"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "vehicules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("modele", sa.String(), nullable=False),
        sa.Column("tarif_par_jour", sa.Float(), nullable=False),
        sa.Column("places", sa.Integer(), nullable=False),
    )


def downgrade():
    op.drop_table("vehicules")

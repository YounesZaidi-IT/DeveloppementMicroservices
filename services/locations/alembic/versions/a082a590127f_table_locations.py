"""Création de la table locations"""

from alembic import op
import sqlalchemy as sa

revision = "a082a590127f"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "locations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("vehicule_id", sa.Integer(), nullable=False),
        sa.Column("date_debut", sa.Date(), nullable=False),
        sa.Column("date_fin", sa.Date(), nullable=False),
        sa.Column("tarif_par_jour", sa.Float(), nullable=False),
        sa.Column("prix_total", sa.Float(), nullable=False),
        sa.Column("statut", sa.String(), nullable=False),
    )


def downgrade():
    op.drop_table("locations")

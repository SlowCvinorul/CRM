"""add password-change flag and employee account link"""
from alembic import op
import sqlalchemy as sa

revision = "7c9f3e2a1b4d"
down_revision = "6badc91879ea"
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table("user") as batch_op:
        batch_op.add_column(sa.Column("employee_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.create_unique_constraint("uq_user_employee_id", ["employee_id"])
        batch_op.create_foreign_key("fk_user_employee_id_employees", "employees", ["employee_id"], ["id"])
    with op.batch_alter_table("user") as batch_op:
        batch_op.alter_column("must_change_password", server_default=None)

def downgrade():
    with op.batch_alter_table("user") as batch_op:
        batch_op.drop_constraint("fk_user_employee_id_employees", type_="foreignkey")
        batch_op.drop_constraint("uq_user_employee_id", type_="unique")
        batch_op.drop_column("must_change_password")
        batch_op.drop_column("employee_id")

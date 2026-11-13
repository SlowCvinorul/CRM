"""add chat

Revision ID: 953925db08b5
Revises: e4980a1dc9c4
Create Date: 2026-11-12 22:13:33.979179

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '953925db08b5'
down_revision = 'e4980a1dc9c4'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('chat_message_new', sa.Column('id', sa.Integer(), primary_key=True), sa.Column('sender_id', sa.Integer(), nullable=False), sa.Column('recipient_id', sa.Integer(), nullable=True), sa.Column('content', sa.Text(), nullable=False), sa.Column('created_at', sa.DateTime(), nullable=False), sa.ForeignKeyConstraint(['sender_id'], ['user.id']), sa.ForeignKeyConstraint(['recipient_id'], ['user.id']))
    op.execute('INSERT INTO chat_message_new (id, sender_id, recipient_id, content, created_at) SELECT id, user_id, NULL, content, created_at FROM chat_message')
    op.drop_table('chat_message')
    op.rename_table('chat_message_new', 'chat_message')


def downgrade():
    op.create_table('chat_message_old', sa.Column('id', sa.Integer(), primary_key=True), sa.Column('user_id', sa.Integer(), nullable=False), sa.Column('content', sa.Text(), nullable=False), sa.Column('created_at', sa.DateTime(), nullable=False), sa.ForeignKeyConstraint(['user_id'], ['user.id']))
    op.execute('INSERT INTO chat_message_old (id, user_id, content, created_at) SELECT id, sender_id, content, created_at FROM chat_message')
    op.drop_table('chat_message')
    op.rename_table('chat_message_old', 'chat_message')

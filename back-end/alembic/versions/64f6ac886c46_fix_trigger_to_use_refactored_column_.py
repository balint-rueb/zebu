"""Fix trigger to use refactored column names

Revision ID: 64f6ac886c46
Revises: b5b6379b6826
Create Date: 2025-11-03 16:44:07.539114

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

import os


# revision identifiers, used by Alembic.
revision: str = '64f6ac886c46'
down_revision: Union[str, Sequence[str], None] = 'b5b6379b6826'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Get the directory of the current script to build absolute paths
sql_dir = os.path.join(os.path.dirname(__file__), '../sql/')
def upgrade() -> None:
    """Upgrade schema."""
    with open(os.path.join(sql_dir, 'set_description_run_value.sql'), 'r') as f:
        op.execute(f.read())

    with open(os.path.join(sql_dir, 'trg_set_description_run_value.sql'), 'r') as f:
        op.execute(f.read())


def downgrade() -> None:
    op.execute('DROP TRIGGER IF EXISTS trg_set_description_run_value ON description_run;')
    op.execute('DROP FUNCTION IF EXISTS set_description_run_value();')
    """Downgrade schema."""


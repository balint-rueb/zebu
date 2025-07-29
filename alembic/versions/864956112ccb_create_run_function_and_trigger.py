"""create run function and trigger

Revision ID: 864956112ccb
Revises: 1d345c85d722
Create Date: 2025-07-29 06:12:17.426659

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

import os


# revision identifiers, used by Alembic.
revision: str = '864956112ccb'
down_revision: Union[str, Sequence[str], None] = '1d345c85d722'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Get the directory of the current script to build absolute paths
sql_dir = os.path.join(os.path.dirname(__file__), '../../src/sql/')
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



from app.models.base import Base
from app.models.user import User  # noqa: F401
from app.models.customer import Customer  # noqa: F401
from app.models.sale import Sale  # noqa: F401
from app.models.action_log import CustomerActionLog  # noqa: F401

# Import all models here as they are created.
# These imports ensure SQLAlchemy registers models
# before Alembic generates migrations.

# Example:
# from app.models.user import User
# from app.models.organization import Organization

from collections.abc import Sequence
from typing import TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

T = TypeVar("T")


async def paginate(
    db: AsyncSession,
    query: Select[T],
    limit: int,
    offset: int,
) -> tuple[int, Sequence[T]]:
    """Generic pagination helper.

    Calculates total count from the base query and applies limit/offset.
    Returns a tuple of (total_count, paginated_items).
    """
    # Derive count query without duplicating where clauses or joins
    count_query = select(func.count()).select_from(query.order_by(None).subquery())
    total = (await db.execute(count_query)).scalar_one()

    # Apply pagination to the ordered query
    paginated_query = query.limit(limit).offset(offset)
    result = await db.execute(paginated_query)
    items = result.scalars().all()

    return total, items

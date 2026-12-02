"""Resolution of human-readable period boundaries into UNIX timestamps."""

from datetime import UTC, date, datetime

from app.application.exceptions import InvalidPricePeriodError, InvalidPricePeriodFormatError

PeriodBoundary = str | date | datetime | int | float


class PeriodResolver:
    """Parse human-readable period boundaries and validate their order."""

    def resolve(self, *, start: PeriodBoundary, end: PeriodBoundary) -> tuple[int, int]:
        """Return the inclusive `[start, end]` range as UNIX seconds UTC.

        Accepted boundaries:
            - `date` objects, resolved to midnight UTC for the start and to
              23:59:59 UTC for the end;
            - naive `datetime` objects, interpreted as UTC;
            - timezone-aware `datetime` objects, converted to UTC;
            - ISO 8601 strings such as `2024-05-01`, `2024-05-01T12:30:00`,
              `2024-05-01 12:30:00`, `2024-05-01T12:30:00Z`,
              `2024-05-01T12:30:00+03:00` and `20240501T123000`;
            - UNIX timestamps as integers or floats;
            - numeric strings with at least 9 digits (HTTP query parameters)
              are treated as UNIX seconds, so `20240501` still means a date.

        Date-only boundaries cover the whole day: the start is 00:00:00 and the
        end is 23:59:59 of the given date. Equal boundaries are valid, so two
        equal dates select the entire day.

        Raises:
            InvalidPricePeriodFormatError: A boundary is not a supported date.
            InvalidPricePeriodError: The end boundary is before the start.
        """
        start_timestamp = self._to_timestamp(start, end_of_day=False)
        end_timestamp = self._to_timestamp(end, end_of_day=True)

        if end_timestamp < start_timestamp:
            raise InvalidPricePeriodError

        return start_timestamp, end_timestamp

    @classmethod
    def _to_timestamp(cls, boundary: PeriodBoundary, *, end_of_day: bool) -> int:
        """Convert one boundary into whole UNIX seconds UTC."""
        if isinstance(boundary, (int, float)):
            return int(boundary)
        if isinstance(boundary, str):
            numeric_timestamp = _numeric_timestamp(boundary)
            if numeric_timestamp is not None:
                return numeric_timestamp

        moment = cls._to_datetime(boundary)
        if end_of_day and cls._is_date_only(boundary):
            moment = moment.replace(hour=23, minute=59, second=59)

        return int(moment.timestamp())

    @staticmethod
    def _to_datetime(boundary: PeriodBoundary) -> datetime:
        """Normalize one boundary into a timezone-aware UTC datetime."""
        if isinstance(boundary, datetime):
            moment = boundary
        elif isinstance(boundary, date):
            moment = datetime(boundary.year, boundary.month, boundary.day, tzinfo=UTC)
        elif isinstance(boundary, str):
            moment = PeriodResolver._parse_iso_boundary(boundary)
        else:
            raise InvalidPricePeriodFormatError(boundary)

        return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment.astimezone(UTC)

    @staticmethod
    def _is_date_only(boundary: str | date | datetime) -> bool:
        """Return whether the boundary names a date without a time component."""
        if isinstance(boundary, datetime):
            return False
        if isinstance(boundary, date):
            return True

        try:
            date.fromisoformat(boundary.strip())
        except ValueError:
            return False
        return True

    @staticmethod
    def _parse_iso_boundary(boundary: str) -> datetime:
        """Parse an ISO 8601 date or datetime string, accepting a lowercase `z`."""
        candidate = boundary.strip()
        if candidate.endswith(("z", "Z")):
            candidate = f"{candidate[:-1]}Z"

        try:
            return datetime.fromisoformat(candidate)
        except ValueError as exc:
            raise InvalidPricePeriodFormatError(boundary) from exc


def _numeric_timestamp(boundary: str) -> int | None:
    """Parse a numeric HTTP query value as UNIX seconds when it cannot be a date."""
    candidate = boundary.strip()
    integer_part, separator, fraction = candidate.partition(".")
    digits = integer_part.lstrip("-")

    if not digits.isdigit() or (separator and not fraction.isdigit()):
        return None
    if len(digits) < 9:
        return None

    return int(float(candidate)) if separator else int(candidate)

import datetime
import enum
from decimal import Decimal
from typing import NamedTuple

from django.db.models import Func, F, Value, Case, When, DecimalField, Q
from django.db.models.functions import Extract
from django.utils import timezone

from apps.currencies.models import Currency
from apps.currencies.models import ExchangeRate


class ConversionStatus(enum.Enum):
    """Explains the outcome of a :func:`convert` call so callers can tell apart
    a genuine converted value from the cases where no conversion was performed.

    This distinction matters because a missing exchange rate (``NO_RATE``) means
    "value unknown", which must never be silently reported as a zero amount.
    """

    CONVERTED = "converted"  # Converted using an exchange rate.
    ZERO_AMOUNT = "zero_amount"  # Amount was zero; result is a known zero.
    SAME_CURRENCY = "same_currency"  # from == to; result is the amount unchanged.
    NO_RATE = "no_rate"  # No exchange rate available; conversion impossible.


class ConversionResult(NamedTuple):
    """Result of :func:`convert`.

    ``amount`` is ``None`` only when ``status is ConversionStatus.NO_RATE``. For
    every other status ``amount`` holds a usable value (a real converted amount,
    a known zero, or the original amount for same-currency conversions).
    """

    amount: Decimal | None
    prefix: str | None
    suffix: str | None
    decimal_places: int | None
    status: ConversionStatus


def get_exchange_rate(
    from_currency: Currency, to_currency: Currency, date: datetime.date
) -> ExchangeRate | None:
    try:
        exchange_rate = (
            ExchangeRate.objects.filter(
                Q(from_currency=from_currency, to_currency=to_currency)
                | Q(from_currency=to_currency, to_currency=from_currency)
            )
            .annotate(
                date_diff=Func(
                    Extract(F("date") - Value(date), "epoch"), function="ABS"
                ),
                effective_rate=Case(
                    When(from_currency=from_currency, then=F("rate")),
                    default=1 / F("rate"),
                    output_field=DecimalField(),
                ),
            )
            .order_by("date_diff")
            .first()
        )

        if exchange_rate is None:
            return None

    except ExchangeRate.DoesNotExist:
        return None

    else:
        return exchange_rate


def convert(
    amount, from_currency: Currency, to_currency: Currency, date=None
) -> ConversionResult:
    if from_currency == to_currency:
        # No conversion needed: the value in the target currency is the amount
        # itself, expressed with the (shared) currency's formatting.
        return ConversionResult(
            amount,
            from_currency.prefix,
            from_currency.suffix,
            from_currency.decimal_places,
            ConversionStatus.SAME_CURRENCY,
        )

    if amount == 0:
        # Zero converts to zero regardless of the rate; this is a known value,
        # not missing data.
        return ConversionResult(
            Decimal("0"),
            to_currency.prefix,
            to_currency.suffix,
            to_currency.decimal_places,
            ConversionStatus.ZERO_AMOUNT,
        )

    if date is None:
        date = timezone.localtime(timezone.now())

    exchange_rate = get_exchange_rate(
        from_currency=from_currency, to_currency=to_currency, date=date
    )

    if exchange_rate is None:
        # No rate available: the converted value is genuinely unknown. Callers
        # must distinguish this from a zero result.
        return ConversionResult(None, None, None, None, ConversionStatus.NO_RATE)

    return ConversionResult(
        amount * exchange_rate.effective_rate,
        to_currency.prefix,
        to_currency.suffix,
        to_currency.decimal_places,
        ConversionStatus.CONVERTED,
    )

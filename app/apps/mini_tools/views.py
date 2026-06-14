from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.common.widgets.decimal import convert_to_decimal
from apps.currencies.models import Currency
from apps.currencies.utils.convert import ConversionStatus, convert
from apps.mini_tools.forms import CurrencyConverterForm
from apps.mini_tools.utils.exchange_rate_map import get_currency_exchange_map


@login_required
def unit_price_calculator(request):
    return render(request, "mini_tools/unit_price_calculator.html")


@login_required
def currency_converter(request):
    rate_map = get_currency_exchange_map()

    form = CurrencyConverterForm()
    return render(
        request,
        "mini_tools/currency_converter/currency_converter.html",
        context={"form": form, "rate_map": rate_map},
    )


@login_required
def currency_converter_convert(request):
    from_value = request.GET.get("from_value")
    from_currency = request.GET.get("from_currency")
    to_currency = request.GET.get("to_currency")

    if from_currency:
        from_currency = Currency.objects.filter(id=from_currency).first()
    if to_currency:
        to_currency = Currency.objects.filter(id=to_currency).first()
    if from_value:
        from_value = convert_to_decimal(from_value)

    rate_missing = False
    if from_currency and to_currency and from_value:
        conversion = convert(
            amount=from_value,
            from_currency=from_currency,
            to_currency=to_currency,
        )
        converted_amount = conversion.amount
        prefix = conversion.prefix or ""
        suffix = conversion.suffix or ""
        decimal_places = conversion.decimal_places or 0
        rate_missing = conversion.status == ConversionStatus.NO_RATE
    else:
        converted_amount = None
        prefix = ""
        suffix = ""
        decimal_places = 0

    return render(
        request,
        "mini_tools/currency_converter/converted_value.html",
        context={
            "converted_amount": converted_amount,
            "prefix": prefix,
            "suffix": suffix,
            "decimal_places": decimal_places,
            "rate_missing": rate_missing,
        },
    )

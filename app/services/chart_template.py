# The template uses the hierarchy code prefixes for readability. Custom codes
# are independent of their parent's code.
ROOTS = {
    "11": ("وجه نقد و بانک", "asset"),
    "12": ("حساب‌های دریافتنی", "asset"),
    "13": ("موجودی کالا", "asset"),
    "14": ("دارایی‌های ثابت", "asset"),
    "21": ("حساب‌های پرداختنی", "liability"),
    "22": ("بدهی‌های مالیاتی", "liability"),
    "31": ("سرمایه", "equity"),
    "32": ("سود و زیان انباشته", "equity"),
    "41": ("درآمد عملیاتی", "revenue"),
    "51": ("بهای تمام‌شده", "expense"),
    "52": ("هزینه‌های اداری و عمومی", "expense"),
}

# purpose -> (label, subsidiary code, detail code)
DEFAULT_ACCOUNTS = {
    "cash": ("صندوق", "1101", "110101"),
    "bank": ("بانک", "1102", "110201"),
    "receivables": ("دریافتنی تجاری", "1201", "120101"),
    "input_tax": ("مالیات و عوارض خرید", "1202", "120201"),
    "inventory": ("موجودی کالا", "1301", "130101"),
    "payables": ("پرداختنی تجاری", "2101", "210101"),
    "output_tax": ("مالیات و عوارض فروش", "2201", "220101"),
    "capital": ("سرمایه ثبت‌شده", "3101", "310101"),
    "retained_earnings": ("سود و زیان انباشته", "3201", "320101"),
    "sales": ("درآمد فروش کالا", "4101", "410101"),
    "service_revenue": ("درآمد فروش خدمات", "4102", "410201"),
    "cost_of_sales": ("بهای تمام‌شده کالای فروش‌رفته", "5101", "510101"),
    "operating_expenses": ("هزینه‌های عملیاتی", "5201", "520101"),
    "bank_fees": ("کارمزد بانکی", "5202", "520201"),
}

NORMAL_BALANCES = {
    "asset": "debit",
    "liability": "credit",
    "equity": "credit",
    "revenue": "credit",
    "expense": "debit",
}

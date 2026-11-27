from datetime import date

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.models import (
    FinanceBalanceSnapshot,
    FinanceDebt,
    FinanceIncome,
    FinanceMonthlyExpense,
    FinanceNetWorth,
)


class Command(BaseCommand):
    help = "为首个 Life OS 用户录入其提供的初始财务记录。"

    @transaction.atomic
    def handle(self, *args, **options):
        user = get_user_model().objects.order_by("date_joined", "id").first()
        if user is None:
            raise CommandError("请先创建管理员账户，再录入初始财务数据。")

        models = (FinanceBalanceSnapshot, FinanceDebt, FinanceIncome, FinanceMonthlyExpense, FinanceNetWorth)
        if any(model.objects.filter(user=user).exists() for model in models):
            raise CommandError(f"用户 {user.username} 已有财务记录，为避免重复没有录入初始数据。")

        snapshot_date = date(2026, 10, 14)
        FinanceBalanceSnapshot.objects.create(
            user=user,
            date=snapshot_date,
            industrial_bank=47000,
            construction_bank=5263,
            stocks=50000,
            binance=6700,
            other=0,
        )
        FinanceDebt.objects.bulk_create([
            FinanceDebt(user=user, date=snapshot_date, creditor="花呗", amount=140000, interest_rate=8, due_date=date(2027, 1, 19), notes="1月19日还6万，4月19日还5万，5月19日还3万"),
            FinanceDebt(user=user, date=snapshot_date, creditor="建行", amount=80782, interest_rate=3, due_date=date(2027, 6, 30), notes="6月30日还5.3万"),
            FinanceDebt(user=user, date=snapshot_date, creditor="民生", amount=15000, interest_rate=8, notes="全部都分期"),
        ])
        FinanceIncome.objects.create(user=user, date=snapshot_date, work=0, side_business=0, game=6)
        FinanceMonthlyExpense.objects.create(
            user=user, month=date(2026, 10, 1), tobacco=900, dining=450,
            housing=224, vehicle=200, shopping=0, other=0,
        )
        FinanceNetWorth.objects.create(
            user=user, date=snapshot_date,
            notes="按原始净资产表录入；资金表含币安6700元，资金账户合计为108963元，请按实际统计口径核对。",
        )
        self.stdout.write(self.style.SUCCESS(f"已为用户 {user.username} 录入初始财务记录。"))

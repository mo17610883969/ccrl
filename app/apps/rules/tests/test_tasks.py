from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TransactionTestCase

from apps.accounts.models import Account
from apps.currencies.models import Currency
from apps.rules.models import (
    TransactionRule,
    TransactionRuleAction,
    UpdateOrCreateTransactionRuleAction,
)
from apps.rules.tasks import check_for_transaction_rules
from apps.transactions.models import Transaction


def run_check_for_transaction_rules_without_worker_wrapper(**kwargs):
    task_func = check_for_transaction_rules.func
    task_func = getattr(task_func, "__wrapped__", task_func)

    return task_func(**kwargs)


class CheckForTransactionRulesTests(TransactionTestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            email="rules@example.com",
            password="testpass123",
        )
        self.currency = Currency.objects.create(
            code="USD",
            name="US Dollar",
            decimal_places=2,
        )
        self.account = Account.objects.create(
            name="Main Account",
            currency=self.currency,
            owner=self.user,
        )

    @patch("apps.rules.signals.check_for_transaction_rules.defer")
    def test_update_or_create_action_can_clear_category_from_none_expression(
        self, mock_defer
    ):
        source_transaction = Transaction.objects.create(
            account=self.account,
            type=Transaction.Type.EXPENSE,
            amount=Decimal("10.00"),
            date=date(2026, 5, 4),
            reference_date=date(2026, 5, 1),
            description="Source without category",
            category=None,
            owner=self.user,
        )
        rule = TransactionRule.objects.create(
            active=True,
            on_create=False,
            on_update=True,
            name="Copy transaction",
            trigger="True",
            owner=self.user,
        )
        UpdateOrCreateTransactionRuleAction.objects.create(
            rule=rule,
            set_account="account_id",
            set_type="'EX'",
            set_date="date",
            set_reference_date="reference_date",
            set_amount="amount",
            set_description="'Generated transaction'",
            set_category="category_name",
        )

        run_check_for_transaction_rules_without_worker_wrapper(
            instance_id=source_transaction.id,
            user_id=self.user.id,
            signal="transaction_updated",
        )

        generated_transaction = Transaction.objects.get(
            description="Generated transaction"
        )
        self.assertIsNone(generated_transaction.category)

    def test_chained_rule_sees_previous_rule_changes(self):
        """Rule A (chain=True) modifies description; Rule B's trigger checks
        the updated description and should fire."""
        from apps.transactions.models import TransactionCategory

        category = TransactionCategory.objects.create(
            name="Auto-assigned", owner=self.user
        )

        transaction = Transaction.objects.create(
            account=self.account,
            type=Transaction.Type.EXPENSE,
            amount=Decimal("25.00"),
            date=date(2026, 6, 1),
            reference_date=date(2026, 6, 1),
            description="Original description",
            owner=self.user,
        )

        # Rule A: change description, chain=True so next rule sees the change
        rule_a = TransactionRule.objects.create(
            active=True,
            on_create=True,
            name="Rule A – rename description",
            trigger="True",
            chain=True,
            order=1,
            owner=self.user,
        )
        TransactionRuleAction.objects.create(
            rule=rule_a,
            field=TransactionRuleAction.Field.description,
            value="'Renamed by Rule A'",
            order=0,
        )

        # Rule B: trigger only matches if Rule A's change is visible
        rule_b = TransactionRule.objects.create(
            active=True,
            on_create=True,
            name="Rule B – assign category if renamed",
            trigger="description == 'Renamed by Rule A'",
            chain=False,
            order=2,
            owner=self.user,
        )
        TransactionRuleAction.objects.create(
            rule=rule_b,
            field=TransactionRuleAction.Field.category,
            value=str(category.id),
            order=0,
        )

        run_check_for_transaction_rules_without_worker_wrapper(
            instance_id=transaction.id,
            user_id=self.user.id,
            signal="transaction_created",
        )

        transaction.refresh_from_db()
        self.assertEqual(transaction.description, "Renamed by Rule A")
        self.assertEqual(
            transaction.category_id,
            category.id,
            "Rule B should have fired because chain propagation made "
            "Rule A's change visible.",
        )

    def test_non_chained_rule_does_not_propagate(self):
        """Rule A (chain=False, the default) modifies description; Rule B's
        trigger should NOT see the change."""
        from apps.transactions.models import TransactionCategory

        category = TransactionCategory.objects.create(
            name="Should-not-assign", owner=self.user
        )

        transaction = Transaction.objects.create(
            account=self.account,
            type=Transaction.Type.EXPENSE,
            amount=Decimal("25.00"),
            date=date(2026, 6, 1),
            reference_date=date(2026, 6, 1),
            description="Original description",
            owner=self.user,
        )

        # Rule A: change description, chain=False (default)
        rule_a = TransactionRule.objects.create(
            active=True,
            on_create=True,
            name="Rule A – rename without chain",
            trigger="True",
            chain=False,
            order=1,
            owner=self.user,
        )
        TransactionRuleAction.objects.create(
            rule=rule_a,
            field=TransactionRuleAction.Field.description,
            value="'Renamed by Rule A'",
            order=0,
        )

        # Rule B: trigger checks the new description — should NOT match
        rule_b = TransactionRule.objects.create(
            active=True,
            on_create=True,
            name="Rule B – should not fire",
            trigger="description == 'Renamed by Rule A'",
            chain=False,
            order=2,
            owner=self.user,
        )
        TransactionRuleAction.objects.create(
            rule=rule_b,
            field=TransactionRuleAction.Field.category,
            value=str(category.id),
            order=0,
        )

        run_check_for_transaction_rules_without_worker_wrapper(
            instance_id=transaction.id,
            user_id=self.user.id,
            signal="transaction_created",
        )

        transaction.refresh_from_db()
        # Rule A still applied its change (save happens regardless of chain)
        self.assertEqual(transaction.description, "Renamed by Rule A")
        # But Rule B did NOT fire because its trigger was evaluated against
        # the original (pre-Rule A) context.
        self.assertIsNone(
            transaction.category_id,
            "Rule B should NOT have fired without chain propagation.",
        )

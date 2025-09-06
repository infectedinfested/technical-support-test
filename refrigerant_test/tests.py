from django.test import TransactionTestCase
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import transaction
from refrigerant.models import Vessel
import threading

class VesselModelTest(TransactionTestCase):
    def setUp(self):
        # Create a new vessel instance for each test method
        self.vessel = Vessel.objects.create(name="Test Vessel", content=50.0)

    def test_withdraw_normal(self):
        self.vessel.withdraw(10)
        self.vessel.refresh_from_db()
        self.assertEqual(self.vessel.content, 40.0)

    def test_withdraw_too_much(self):
        with self.assertRaises(ValidationError):
            self.vessel.withdraw(60)

    def test_withdraw_empty_vessel(self):
        self.vessel.content = 0
        self.vessel.save()
        with self.assertRaises(ValidationError):
            self.vessel.withdraw(1)

    def test_concurrent_withdraw(self):
        barrier = threading.Barrier(2)

        def user1():
            barrier.wait()
            try:
                with transaction.atomic():
                    v = Vessel.objects.select_for_update().get(id=self.vessel.id)
                    v.withdraw(30)
            except ValidationError:
                pass

        def user2():
            barrier.wait()
            try:
                with transaction.atomic():
                    v = Vessel.objects.select_for_update().get(id=self.vessel.id)
                    v.withdraw(30)
            except ValidationError:
                pass

        t1 = threading.Thread(target=user1)
        t2 = threading.Thread(target=user2)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        self.vessel.refresh_from_db()
        self.assertGreaterEqual(self.vessel.content, 0)
        self.assertLessEqual(self.vessel.content, 50)


class WithdrawCommandTest(TransactionTestCase):
    def test_withdraw_command_runs(self):
        Vessel.objects.create(id=1, name="Command Vessel", content=50.0)
        call_command('withdraw')
        vessel = Vessel.objects.get(id=1)
        self.assertIsNotNone(vessel)
        self.assertGreaterEqual(vessel.content, 0)
        self.assertLessEqual(vessel.content, 50)

    def test_withdraw_command_triggers_validationerror_empty(self):
        # Start with empty vessel so command threads hit ValidationError
        Vessel.objects.create(id=1, name="Empty Vessel", content=0.0)
        call_command('withdraw')  # should print ValidationError message
        vessel = Vessel.objects.get(id=1)
        self.assertEqual(vessel.content, 0.0)

    def test_withdraw_command_triggers_validationerror_too_much(self):
        # Start with a vessel that has less than one thread will try to withdraw
        Vessel.objects.create(id=1, name="Small Vessel", content=5.0)
        call_command('withdraw')  # one thread withdraws, the other should hit ValidationError
        vessel = Vessel.objects.get(id=1)
        self.assertGreaterEqual(vessel.content, 0.0)
        self.assertLessEqual(vessel.content, 5.0)
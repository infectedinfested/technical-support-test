from django.db import models
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError
from django.db import transaction


class Vessel(models.Model):
    name = models.CharField(max_length=100)
    content = models.FloatField(validators=[MinValueValidator(0.0)])

    def withdraw(self, amount):
        with transaction.atomic():
            vessel = Vessel.objects.select_for_update().get(id=self.id)

            if vessel.content <= 0:
                raise ValidationError("Vessel is empty and cannot withdraw any more.")
            elif amount > vessel.content:
                raise ValidationError(f"Cannot withdraw {amount}, only {vessel.content} available.")

            vessel.content -= amount
            vessel.full_clean()
            vessel.save()




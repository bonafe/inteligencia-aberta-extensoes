from django.core.management.base import BaseCommand

from apps.extensoes.nucleo import Organization

from ia_plantaterra.models import Importacao
from ia_plantaterra.projecao import reconstruir


class Command(BaseCommand):
    help = "Refaz SAFs, linhas, plantios e histórico a partir dos backups guardados."

    def handle(self, *args, **options):
        ids = Importacao.objects.values_list("tenant_id", flat=True).distinct()
        for org in Organization.objects.filter(pk__in=ids):
            self.stdout.write(f"{org.name}: {reconstruir(org)} plantio(s)")

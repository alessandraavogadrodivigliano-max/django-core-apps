from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from .models import Soggetto


@staff_member_required
def get_categoria_abituale(request):
    soggetto_id = request.GET.get('soggetto_id')
    data = {'categoria_id': None}
    if soggetto_id:
        try:
            soggetto = Soggetto.objects.get(pk=soggetto_id)

            if soggetto.categoria_abituale:  # Sostituisci con il nome esatto del tuo campo
                data = {
                    'categoria_id': soggetto.categoria_abituale.id,
                }
        except Soggetto.DoesNotExist:
            pass
    return JsonResponse(data)

from django.http import JsonResponse
from django.urls import path
from example import item


def view(request, item_id):
    return JsonResponse(item(item_id))


urlpatterns = [path("items/<int:item_id>", view)]

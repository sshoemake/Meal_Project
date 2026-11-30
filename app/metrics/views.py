from django.db.models import Count
from django.shortcuts import render
from django.views.generic import (
    ListView,
)

from app.carts.models import Cart
from app.carts.views import cart_header_lists


def home(request):
    return render(request, "metrics/home.html")


class MetricsListView(ListView):
    template_name = "metrics/home.html"

    def get_queryset(self):
        queryset = (
            Cart.objects.filter(meals__isnull=False)
            .values("meals__id", "meals__name")
            .annotate(total=Count("meals"))
            .order_by("-total", "meals__name")[:10]
        )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(cart_header_lists(self.request))
        return context

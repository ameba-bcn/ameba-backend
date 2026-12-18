from django.contrib import admin
from django.db.models import Case, IntegerField, Value, When

from api.models import Discount, DiscountCode


# Order and label used to group the items in the discount form: events first,
# then shop articles, then subscriptions, then any other item.
ITEM_TYPE_LABELS = {
    'event': 'Evento',
    'article': 'Artículo',
    'subscription': 'Suscripción',
    'item': 'Ítem',
}


class DiscountAdmin(admin.ModelAdmin):
    fieldsets = [
        (None, {'fields': ['name', 'value', 'is_single_use', 'items', 'groups',
                           'need_code']})
    ]
    list_display = ['name', 'value', 'need_code', 'is_single_use']
    # Two-pane selector with a search box, instead of the plain multi-select.
    filter_horizontal = ['items', 'groups']

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == 'items':
            kwargs['queryset'] = (
                db_field.related_model.objects
                # Loads the event/article/subscription row in the same query,
                # so get_type() below does not hit the database per item.
                .select_related('event', 'article', 'subscription')
                .annotate(type_order=Case(
                    When(event__isnull=False, then=Value(0)),
                    When(article__isnull=False, then=Value(1)),
                    When(subscription__isnull=False, then=Value(2)),
                    default=Value(3),
                    output_field=IntegerField(),
                ))
                .order_by('type_order', '-order')
            )
        field = super().formfield_for_manytomany(db_field, request, **kwargs)
        if db_field.name == 'items':
            # Prefix each option with its type, e.g. "[Evento] Khat: Workshop",
            # so the search box can also filter by type.
            field.label_from_instance = lambda item: '[{}] {}{}'.format(
                ITEM_TYPE_LABELS[item.get_type()],
                item.name,
                '' if item.is_active else ' (inactivo)',
            )
        return field


admin.site.register(Discount, DiscountAdmin)


class DiscountCodeAdmin(admin.ModelAdmin):
    fields = ['code', 'user', 'discount', 'days_period', 'is_expired']
    readonly_fields = ['is_expired']


admin.site.register(DiscountCode, DiscountCodeAdmin)

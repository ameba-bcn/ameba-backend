from django.forms.models import BaseInlineFormSet
from django.utils.html import mark_safe
from django.utils.translation import gettext as _
from django.contrib import admin
from modeltranslation.admin import TranslationAdmin

from api.models import (
    Discount, Item, ItemVariant, ItemAttribute, ItemAttributeType
)
from api.signals.discounts import invalidate_discount_dependent_cache_on_commit


class ItemVariantInline(admin.TabularInline):
    fields = ['id', 'attributes', 'stock', 'price', 'acquired_by']
    readonly_fields = ('id', )
    model = ItemVariant
    extra = 0
    verbose_name = 'Variant'
    verbose_name_plural = 'Variants'
    formset = BaseInlineFormSet


class DiscountChoiceInLine(admin.TabularInline):
    model = Discount.items.through
    extra = 0
    verbose_name = 'Discount'
    verbose_name_plural = 'Discounts'
    formset = BaseInlineFormSet
    fk_name = 'item'


class ImageChoiceInLine(admin.TabularInline):
    model = Item.images.through
    extra = 0
    verbose_name = 'Image'
    formset = BaseInlineFormSet
    fields = ('image', 'preview')
    readonly_fields = ('preview', )

    def preview(self, obj):
        img_tag = '<img src="{}" width="150" height="150" />'
        if obj.image:
            return mark_safe(img_tag.format(obj.image.url))

    preview.short_description = _('Preview')
    preview.allow_tags = True


class BaseItemAdmin(TranslationAdmin):
    fields = [
        'name', 'description', 'is_active', 'order', 'price', 'created',
        'updated', 'stock', 'saved_by'
    ]
    inlines = [ImageChoiceInLine, ItemVariantInline, DiscountChoiceInLine]
    readonly_fields = ['created', 'updated', 'price_range', 'stock', 'price']
    list_display = ['name', 'price_range', 'order', 'preview', 'stock']

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        # The discounts inline saves M2M rows, which send no signals: drop the
        # cached public responses (`member_discount`) once it is committed.
        invalidate_discount_dependent_cache_on_commit()

    def preview(self, obj):
        img_tag = '<img src="{}" width="75" height="75" style="margin:10px" />'
        preview = '<div>{images}</div>'
        images = ''.join(
            img_tag.format(image.image.url) for image in obj.images.all()
        )
        return mark_safe(preview.format(images=images))

    preview.short_description = _('Preview')
    preview.allow_tags = True


admin.site.register(Item, BaseItemAdmin)


class ItemAttributeAdmin(admin.ModelAdmin):
    fields = ('attribute', 'value')
    list_display = ('attribute', 'value')


admin.site.register(ItemAttribute, ItemAttributeAdmin)


class ItemAttributeTypeAdmin(TranslationAdmin):
    fields = ('name', )
    list_display = ('name', )


admin.site.register(ItemAttributeType, ItemAttributeTypeAdmin)

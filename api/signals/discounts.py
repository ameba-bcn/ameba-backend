""" Keep the shared anonymous response cache in sync with discounts.

Public item responses expose `member_discount`, which is computed from the
`Discount` objects linked to an item and from their groups. Anonymous
responses are cached without expiry, so any change to a discount, to the items
it applies to or to the groups it targets has to drop those cached responses.

This covers the Discount admin and code (save, delete, M2M add/remove/clear).
The discounts inline of the Item/Event admin edits the M2M rows directly, and
Django sends no save/delete signals for those auto-created rows: that path is
handled in `BaseItemAdmin.save_related` (api/admin/item.py).

Invalidation runs after the transaction commits, so a concurrent request can't
re-cache the old values in between.
"""
from django.db import transaction
from django.db.models.signals import post_save, post_delete, m2m_changed
from django.dispatch import receiver

import api.cache_utils as cache_utils
from api.models import Discount


def invalidate_discount_dependent_cache_on_commit():
    transaction.on_commit(
        lambda: cache_utils.invalidate_model_name_cache('Discount')
    )


@receiver(post_save, sender=Discount)
@receiver(post_delete, sender=Discount)
def on_discount_saved_or_deleted(sender, **kwargs):
    invalidate_discount_dependent_cache_on_commit()


@receiver(m2m_changed, sender=Discount.items.through)
@receiver(m2m_changed, sender=Discount.groups.through)
def on_discount_relations_changed(sender, action, **kwargs):
    if action in ('post_add', 'post_remove', 'post_clear'):
        invalidate_discount_dependent_cache_on_commit()

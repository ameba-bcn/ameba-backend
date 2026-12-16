from rest_framework import serializers

from api.serializers.item import ItemDetailSerializer, ItemListSerializer
from api.models import Event


class EventListSerializer(ItemListSerializer):
    type = serializers.SlugRelatedField(slug_field='name', read_only=True)

    class Meta:
        model = Event
        fields = ['header'] + ItemListSerializer.Meta.fields + ['type', 'cancelled', 'datetime']


class EventDetailSerializer(ItemDetailSerializer):
    type = serializers.SlugRelatedField(slug_field='name', read_only=True)
    # Discount a member would get (same for every viewer, unlike `discount`,
    # which is the discount of the requesting user)
    member_discount = serializers.IntegerField(
        source='get_member_discount_value', read_only=True
    )

    class Meta:
        model = Event
        fields = ['header'] + ItemDetailSerializer.Meta.fields + [
            'datetime', 'address', 'maps_url', 'type', 'cancelled',
            'member_discount'
        ]


class UserSavedEventsListSerializer(serializers.ModelSerializer):
    event = serializers.SlugRelatedField(
        source='item', slug_field='id', queryset=Event.objects.all()
    )

    class Meta:
        model = Event.saved_by.through
        fields = ['event']

    def create(self, validated_data):
        user = self._get_user()
        validated_data['user'] = user
        return super().create(validated_data)

    def _get_user(self):
        request = self.context.get('request')
        if request.user.is_authenticated:
            return request.user

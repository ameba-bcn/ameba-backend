import time
from types import SimpleNamespace
from unittest import mock
from django.contrib.auth.models import Group
from django.test import tag
from api.tests._helpers import BaseTest, check_structure
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken

from api.models.cart import Cart, SHIPPING_SURCHARGE_CENTS
from api.models.user import User
from api.models import (
    Item,
    ItemVariant,
    ItemAttribute,
    ItemAttributeType,
    Subscription,
    Member,
    Event,
    Article,
)
import api.exceptions as api_exceptions
import api.tests.helpers.items as items_helpers


class BaseCartTest(BaseTest):
    DETAIL_ENDPOINT = '/api/carts/{pk}/'
    LIST_ENDPOINT = '/api/carts/'
    CHECKOUT_ENDPOINT = '/api/carts/{pk}/checkout/'
    PAYMENT_ENDPOINT = '/api/carts/{pk}/payment/'

    @staticmethod
    def get_user(user_tag=None, member_profile=False):
        user_props = {
            'username': f'User {user_tag or 0}',
            'password': 'passwordsitomio',
            'email': f'amebauser_{user_tag or 0}@ameba.cat',
            'is_active': True
        }

        user = User.objects.create(**user_props)

        if member_profile:
            Member.objects.create(
                user=user,
                identity_card='12345678A',
                first_name='Obvious',
                last_name='Lee',
                phone_number='123456789'
            )
        return user

    @staticmethod
    def get_token(user):
        return RefreshToken.for_user(user)

    def checkout(self, pk='current', token=None):
        self._authenticate(token=token)
        return self.client.get(self.CHECKOUT_ENDPOINT.format(pk=pk))

    def payment(self, pk='current', token=None):
        self._authenticate(token=token)
        return self.client.get(
            self.PAYMENT_ENDPOINT.format(pk=pk)
        )

    def get_cart(self, user=None, item_variants=None, for_free=False,
                 item_class=Item):
        cart = Cart.objects.create(user=user)
        if item_variants:
            self.create_items_variants(item_variants, for_free=for_free,
                                       item_class=item_class)
            cart.item_variants.set(item_variants)
        return cart

    @staticmethod
    def check_ownership(cart, user):
        cart.refresh_from_db()
        return cart.user == user

    def create_items_variants(self, item_variants, for_free=False,
                              item_class=Item):
        if item_variants:
            item_id = item_variants[0]
            attrs = dict(
                id=item_id,
                name=f'item_{item_id}',
                description=f'This is the item {item_id}',
                is_active=True
            )
            if item_class is Subscription:
                group, created = Group.objects.get_or_create(
                    name='ameba_member'
                )
                attrs['group'] = group

            item = item_class.objects.create(**attrs)
            for item_variant in item_variants:
                cart_data = dict(
                    id=item_variant,
                    item=item,
                    price=0 if for_free else item_variant * 10,
                    stock=item_variant
                )
                item_variant = ItemVariant.objects.create(**cart_data)
                self.create_attributes(item_variant)

    def create_attributes(self, item_variant):
        color = ItemAttributeType.objects.create(name='color')
        size = ItemAttributeType.objects.create(name='size')
        for att, value in (
            (color, 'red'), (size, 'm'), (color, 'green'), (size, 'l')
        ):
            attribute = ItemAttribute.objects.create(attribute=att,
                                                     value=value)
            item_variant.attributes.add(attribute)


class TestGetCart(BaseCartTest):

    def test_get_no_auth_no_owned_id_cart_returns_200(self):
        cart = self.get_cart()
        response = self._get(pk=cart.pk)

        response_struct = {
            "id": str(cart.id),
            "user": None,
            "total": "0.00 €",
            "count": 0,
            "item_variants": [],
            "item_variant_ids": [],
            "discount_code": None,
            "delivery_method": "",
            "pickup_location": "",
            "shipping_name": "",
            "shipping_address": "",
            "shipping_postal_code": "",
            "shipping_city": "",
            "state": {
                "has_user": False,
                "has_member_profile": False,
                "has_memberships": False,
                "has_articles": False,
                "has_events": False,
                "has_subscriptions": False,
                "needs_checkout": True
            }
        }

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, response_struct)

    def test_get_no_auth_no_owned_current_cart_returns_401(self):
        response = self._get(pk='current')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_get_no_auth_owned_others_id_cart_returns_401(self):
        user = self.get_user()
        cart = self.get_cart(user=user)
        response = self._get(pk=cart.pk)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_get_auth_no_owned_id_cart_returns_200_and_get_ownership(self):
        user = self.get_user()
        token = self.get_token(user)
        cart = self.get_cart()
        response = self._get(pk=cart.id, token=token.access_token)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(self.check_ownership(cart, user))

    def test_get_auth_no_owned_current_cart_returns_200_and_get_ownership(self):
        user = self.get_user()
        self.assertIsNone(user.cart)

        token = self.get_token(user)
        response = self._get(pk='current', token=token.access_token)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        user.refresh_from_db()
        self.assertTrue(user.cart)

    def test_get_auth_owned_id_cart_returns_200(self):
        user = self.get_user()
        token = self.get_token(user)
        cart = self.get_cart(user)

        response = self._get(pk=cart.id, token=token.access_token)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_get_auth_owned_others_id_cart_returns_401(self):
        user = self.get_user()
        user_2 = self.get_user(2)
        token = self.get_token(user)
        cart = self.get_cart(user_2)

        response = self._get(pk=cart.id, token=token.access_token)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_get_auth_owned_current_cart_returns_200(self):
        user = self.get_user()
        token = self.get_token(user)
        cart = self.get_cart(user)

        response = self._get(pk='current', token=token.access_token)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], str(cart.id))


class TestPostCarts(BaseCartTest):

    def _get_body(self, items, other_keys):
        body = {}
        if type(items) is list:
            body['item_variant_ids'] = items
            self.create_items_variants(items)
        if other_keys:
            for key in other_keys:
                body[key] = 'whatever value'
        return body

    def _perform_request(self, auth, previous_cart, body):
        token = None
        cart = None
        if auth:
            user = self.get_user()
            token = self.get_token(user).access_token
            if previous_cart:
                cart = self.get_cart(user)
        response = self._create(props=body, token=token)
        if cart:
            self.assertTrue(response.data.get('id', False))
            self.assertNotEqual(response.data.get('id', None), str(cart.id))
        return response

    def _check_response_body(self, items, response):
        self.assertEqual(len(items or []), response.data['count'])

    def _execute_test(self, test_attrs):
        body = self._get_body(test_attrs['item_variant_ids'], test_attrs['other_keys'])
        response = self._perform_request(
            auth=test_attrs['auth'],
            previous_cart=test_attrs['previous_cart'],
            body=body
        )
        self.assertEqual(response.status_code, test_attrs['returns'])
        self._check_response_body(test_attrs['item_variant_ids'], response)

    def test_post_no_auth_no_items_returns_200(self):
        test_attrs = dict(
            auth=False,
            previous_cart=False,
            item_variant_ids=None,
            other_keys=None,
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_no_auth_no_items_other_keys_returns_200(self):
        test_attrs = dict(
            auth=False,
            previous_cart=False,
            item_variant_ids=None,
            other_keys=['my_key', 'cart', 'user'],
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_no_auth_items_key_returns_200(self):
        test_attrs = dict(
            auth=False,
            previous_cart=False,
            item_variant_ids=[],
            other_keys=None,
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_no_auth_items_key_other_keys_returns_200(self):
        test_attrs = dict(
            auth=False,
            previous_cart=False,
            item_variant_ids=[],
            other_keys=['my_key', 'cart', 'user'],
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_no_auth_items_returns_200(self):
        test_attrs = dict(
            auth=False,
            previous_cart=False,
            item_variant_ids=[1, 2],
            other_keys=None,
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_no_auth_items_other_keys_returns_200(self):
        test_attrs = dict(
            auth=False,
            previous_cart=False,
            item_variant_ids=[1, 2],
            other_keys=['my_key', 'cart', 'user'],
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_auth_no_items_returns_200(self):
        test_attrs = dict(
            auth=True,
            previous_cart=False,
            item_variant_ids=None,
            other_keys=None,
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_auth_no_items_other_keys_returns_200(self):
        test_attrs = dict(
            auth=True,
            previous_cart=False,
            item_variant_ids=None,
            other_keys=['my_key', 'cart', 'user'],
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_auth_items_key_returns_200(self):
        test_attrs = dict(
            auth=True,
            previous_cart=False,
            item_variant_ids=[],
            other_keys=None,
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_auth_items_key_other_keys_returns_200(self):
        test_attrs = dict(
            auth=True,
            previous_cart=False,
            item_variant_ids=[],
            other_keys=['my_key', 'cart', 'user'],
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    @tag('post_cart')
    def test_post_auth_items_returns_200(self):
        test_attrs = dict(
            auth=True,
            previous_cart=False,
            item_variant_ids=[1, 2],
            other_keys=None,
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_auth_items_other_keys_returns_200(self):
        test_attrs = dict(
            auth=True,
            previous_cart=False,
            item_variant_ids=[1, 2],
            other_keys=['my_key', 'cart', 'user'],
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_auth_with_previous_cart_no_items_returns_200(self):
        test_attrs = dict(
            auth=True,
            previous_cart=True,
            item_variant_ids=None,
            other_keys=None,
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_auth_with_previous_no_items_other_keys_returns_200(self):
        test_attrs = dict(
            auth=True,
            previous_cart=True,
            item_variant_ids=None,
            other_keys=['my_key', 'cart', 'user'],
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_auth_with_previous_items_key_returns_200(self):
        test_attrs = dict(
            auth=True,
            previous_cart=True,
            item_variant_ids=[],
            other_keys=None,
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_auth_with_previous_items_key_other_keys_returns_200(self):
        test_attrs = dict(
            auth=True,
            previous_cart=True,
            item_variant_ids=[],
            other_keys=['my_key', 'cart', 'user'],
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_auth_with_previous_items_returns_200(self):
        test_attrs = dict(
            auth=True,
            previous_cart=True,
            item_variant_ids=[1, 2],
            other_keys=None,
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)

    def test_post_auth_with_previous_items_other_keys_returns_200(self):
        test_attrs = dict(
            auth=True,
            previous_cart=True,
            item_variant_ids=[1, 2],
            other_keys=['my_key', 'cart', 'user'],
            returns=status.HTTP_201_CREATED
        )
        self._execute_test(test_attrs)


class TestPatchCart(BaseCartTest):

    def _execute_test(self, current_items, new_items, auth, current_label,
                      status_code, discount_code=None):

        self.create_items_variants(current_items)
        self.create_items_variants(new_items)

        request_body = None
        if type(new_items) is list:
            request_body = {
                'item_variant_ids': new_items
            }
        if type(discount_code) is str:
            if not request_body:
                request_body = {}
            request_body['discount_code'] = discount_code

        token = None
        if auth:
            user = self.get_user()
            token = self.get_token(user).access_token
            cart = self.get_cart(user=user)
        else:
            cart = self.get_cart()

        if current_items:
            for item in current_items:
                cart.item_variants.add(item)

        cart_id = current_label or cart.id
        response = self._partial_update(
            pk=cart_id, token=token, props=request_body
        )

        self.assertEqual(response.status_code, status_code)

        if status_code != 200:
            return

        if type(new_items) is list:
            cart_count = len(new_items)
        elif current_items:
            cart_count = len(current_items)
        else:
            cart_count = 0

        self.assertEqual(response.data['count'], cart_count)
        self.assertEqual(response.data['id'], str(cart.id))

    def test_patch_anon_existing_empty_cart_gets_updated_with_items(self):
        current_items = []
        new_items = [1, 2]
        auth = False
        current_label = False
        status_code = status.HTTP_200_OK

        self._execute_test(current_items, new_items, auth, current_label,
                           status_code)

    def test_patch_anon_existing_empty_cart_stays_empty_no_items(self):
        current_items = []
        new_items = None
        auth = False
        current_label = False
        status_code = status.HTTP_200_OK

        self._execute_test(current_items, new_items, auth, current_label,
                           status_code)

    def test_patch_anon_existing_cart_stays_equal_no_items_key(self):
        current_items = [1, 2]
        new_items = None
        auth = False
        current_label = False
        status_code = status.HTTP_200_OK

        self._execute_test(current_items, new_items, auth, current_label,
                           status_code)

    def test_path_anon_existing_cart_empty_after_sending_empty_items_list(self):
        current_items = [1, 2]
        new_items = []
        auth = False
        current_label = False
        status_code = status.HTTP_200_OK

        self._execute_test(current_items, new_items, auth, current_label,
                           status_code)

    def test_path_auth_current_label_updates_user_cart(self):
        current_items = [1, 2]
        new_items = []
        auth = True
        current_label = 'current'
        status_code = status.HTTP_200_OK

        self._execute_test(current_items, new_items, auth, current_label,
                           status_code)

    def test_path_auth_current_id_updates_user_cart(self):
        current_items = [1, 2]
        new_items = []
        auth = True
        current_label = None
        status_code = status.HTTP_200_OK

        self._execute_test(current_items, new_items, auth, current_label,
                           status_code)

    @tag("patch_cart")
    def test_path_current_cart_with_non_existent_discount_6_chars(self):
        current_items = [1, 2]
        new_items = []
        auth = True
        current_label = None
        status_code = status.HTTP_400_BAD_REQUEST
        discount_code = 'ABCDEF'

        self._execute_test(current_items, new_items, auth, current_label,
                           status_code, discount_code)

    @tag("patch_cart")
    def test_path_current_cart_with_discount_less_than_6(self):
        current_items = [1, 2]
        new_items = []
        auth = True
        current_label = None
        status_code = status.HTTP_400_BAD_REQUEST
        discount_code = 'ABCD'

        self._execute_test(current_items, new_items, auth, current_label,
                           status_code, discount_code)

    @tag("patch_cart")
    def test_path_current_cart_with_discount_more_than_6(self):
        current_items = [1, 2]
        new_items = []
        auth = True
        current_label = None
        status_code = status.HTTP_400_BAD_REQUEST
        discount_code = 'ABCDASDASD'

        self._execute_test(current_items, new_items, auth, current_label,
                           status_code, discount_code)

    def test_path_auth_anon_cart_replaces_old_user_cart(self):
        user = self.get_user()
        token = self.get_token(user)
        user_cart = self.get_cart(user)
        cart = self.get_cart()

        response = self._partial_update(
            pk=cart.id, token=token.access_token, props={}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertEqual(user.cart.id, cart.id)
        self.assertFalse(Cart.objects.filter(id=user_cart.id).exists())

    def test_path_auth_current_label_creates_new_cart_for_user(self):
        user = self.get_user()
        token = self.get_token(user).access_token
        body = {'item_variant_ids': [1, 2]}
        self.create_items_variants(body['item_variant_ids'])

        response = self._partial_update('current', token, body)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], len(body['item_variant_ids']))
        self.assertIs(type(response.data['item_variants'][0]['variant_details']), dict)

    def test_path_auth_others_cart_not_allowed(self):
        user = self.get_user(1)
        token = self.get_token(user).access_token

        body = {'item_variant_ids': [1, 2]}

        user_2 = self.get_user(2)
        token_2 = self.get_token(user_2).access_token
        cart_2 = self.get_cart(user=user_2, item_variants=body.get('item_variant_ids'))

        response = self._partial_update(cart_2.id, token, body)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        response_2 = self._get(pk=cart_2.id, token=token_2)
        self.assertEqual(response_2.data['count'], len(body.get('item_variant_ids')))


class TestCartCheckout(BaseCartTest):
    DETAIL_ENDPOINT = '/api/carts/{pk}/checkout/'

    def test_not_authenticated_checkout_returns_401(self):
        cart = self.get_cart(item_variants=[1, 2])
        response = self._get(pk=cart.id)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_cart_with_multiple_subscriptions_returns_400(self):
        user = self.get_user(1, member_profile=True)
        token = self.get_token(user).access_token
        cart = self.get_cart(
            user=user, item_variants=[1, 2], item_class=Subscription
        )
        response = self._get(pk=cart.id, token=token)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cart_with_one_subscription_returns_200(self):
        user = self.get_user(1, member_profile=True)
        token = self.get_token(user).access_token
        cart = self.get_cart(
            user=user, item_variants=[1], item_class=Subscription
        )
        response = self._get(pk=cart.id, token=token)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_subscription_from_user_without_member_profile_returns_400(self):
        user = self.get_user(1, member_profile=False)
        token = self.get_token(user).access_token
        cart = self.get_cart(
            user=user, item_variants=[1], item_class=Subscription
        )
        response = self._get(pk=cart.id, token=token)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_checkout_event_not_acquired_by_user_returns_200(self):
        user = self.get_user(1)
        token = self.get_token(user).access_token
        other_user = self.get_user(2)

        item_variant = next(items_helpers.create_items_variants(
            [10], item_class=Event
        ))

        ThroughModel = ItemVariant.acquired_by.through
        ThroughModel.objects.create(
            id=user.pk, itemvariant=item_variant, user=other_user
        )

        cart = Cart.objects.create(user=user)
        cart.item_variants.add(item_variant)

        response = self._get(pk=cart.id, token=token)
        self.assertEqual(response.status_code, status.HTTP_200_OK)


class TestCartStateFlow(BaseCartTest):

    def test_new_cart_has_no_state(self):
        user = self.get_user(1)
        token = self.get_token(user).access_token
        cart = self.get_cart(user=user, item_variants=[1, 2])
        response = self._get(pk=cart.id, token=token)
        self.assertIn('state', response.data)

        cart_state = response.data.get('state')

        self.assertTrue(cart_state['has_user'])
        self.assertFalse(cart_state['has_member_profile'])
        self.assertFalse(cart_state['has_memberships'])
        self.assertFalse(cart_state['has_articles'])
        self.assertFalse(cart_state['has_events'])
        self.assertFalse(cart_state['has_subscriptions'])
        self.assertTrue(cart_state['needs_checkout'])


class TestRegisterWithCart(BaseCartTest):

    def register_user(self, props):
        return self.client.post('/api/users/', props, follow=True)

    def test_passing_cart_to_register_form(self):
        cart = self.get_cart(item_variants=[1, 2])

        user_props = {
            'username': 'username1',
            'email': 'username1@ameba.cat',
            'password': 'mypassword',
            'cart_id': str(cart.id)
        }

        response = self.register_user(props=user_props)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        cart.refresh_from_db()
        self.assertTrue(cart.user)


class TestCartPayment(BaseCartTest):

    def test_payment_checked_out_cart_returns_info(self):
        user = self.get_user(1)
        token = self.get_token(user).access_token
        cart = self.get_cart(user=user, item_variants=[10])

        response = self.checkout(token=token)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.payment(token=token)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('client_secret', response.data)
        self.assertIn('payment_intent_id', response.data)
        self.assertIsNotNone(response.data['client_secret'])
        self.assertIsNotNone(response.data['payment_intent_id'])

    def test_changed_cart_requires_checkout_before_payment(self):
        user = self.get_user(1)
        token = self.get_token(user).access_token
        cart = self.get_cart(user=user, item_variants=[1, 2, 3])

        response = self.checkout(token=token)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self._partial_update(
            pk='current', token=token, props={'item_variant_ids': [1, 2]}
        )

        response = self.payment(pk='current', token=token)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        response = self._get(pk='current', token=token)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data.get('state')['needs_checkout'])


class TestCartAmountRounding(BaseCartTest):
    """ Cart.amount works in cents, but the discount fraction is a binary
    float, so the running total can land a hair below the true value. """

    @staticmethod
    def _cart_item(amount, discount_value):
        return {
            'item_variant': SimpleNamespace(amount=amount),
            'discount': SimpleNamespace(value=discount_value),
        }

    def test_amount_rounds_instead_of_truncating(self):
        # 20,00€ menos un 90% son 2,00€, pero 1. - 90/100. es
        # 0.09999999999999998 y el producto queda en 199.99999999999994:
        # truncar daba 1,99€, un céntimo de menos en la factura de Stripe.
        cart = self.get_cart(item_variants=[1], item_class=Article)
        with mock.patch.object(
            Cart, 'get_cart_items_with_discounts',
            return_value=[self._cart_item(2000, 90)]
        ):
            self.assertEqual(cart.amount, 200)

    def test_amount_rounds_with_several_discounted_items(self):
        cart = self.get_cart(item_variants=[1], item_class=Article)
        items = [self._cart_item(2000, 90), self._cart_item(1500, 90)]
        with mock.patch.object(
            Cart, 'get_cart_items_with_discounts', return_value=items
        ):
            self.assertEqual(cart.amount, 350)


class TestCartDeliveryMethod(BaseCartTest):
    """ Shop (article) purchases need a delivery method: pickup at a fixed
    address (free) or shipping to mainland Spain (+7,00€ surcharge). """

    def test_amount_excludes_surcharge_when_no_delivery_method(self):
        cart = self.get_cart(item_variants=[1, 2], item_class=Article)
        self.assertEqual(cart.amount, cart.base_amount)

    def test_amount_excludes_surcharge_when_pickup(self):
        cart = self.get_cart(item_variants=[1, 2], item_class=Article)
        cart.delivery_method = 'pickup'
        cart.pickup_location = 'trama'
        cart.save()
        self.assertEqual(cart.amount, cart.base_amount)

    def test_amount_includes_surcharge_when_shipping(self):
        cart = self.get_cart(item_variants=[1, 2], item_class=Article)
        cart.delivery_method = 'shipping'
        cart.save()
        self.assertEqual(cart.amount, cart.base_amount + SHIPPING_SURCHARGE_CENTS)

    def test_surcharge_never_added_to_base_amount(self):
        cart = self.get_cart(item_variants=[1, 2], item_class=Article)
        base_amount = cart.base_amount
        cart.delivery_method = 'shipping'
        cart.save()
        self.assertEqual(cart.base_amount, base_amount)

    def test_checkout_without_articles_does_not_require_delivery_method(self):
        user = self.get_user()
        cart = self.get_cart(user=user, item_variants=[1, 2], item_class=Item)
        # Should not raise despite delivery_method being blank.
        cart.is_checkout_able()

    def test_checkout_with_articles_and_no_delivery_method_raises(self):
        user = self.get_user()
        cart = self.get_cart(user=user, item_variants=[1, 2], item_class=Article)
        with self.assertRaises(api_exceptions.CartDeliveryMethodRequired):
            cart.is_checkout_able()

    def test_checkout_with_articles_and_pickup_passes(self):
        user = self.get_user()
        cart = self.get_cart(user=user, item_variants=[1, 2], item_class=Article)
        cart.delivery_method = 'pickup'
        cart.pickup_location = 'trama'
        cart.save()
        cart.is_checkout_able()

    def test_checkout_with_articles_and_incomplete_shipping_raises(self):
        user = self.get_user()
        cart = self.get_cart(user=user, item_variants=[1, 2], item_class=Article)
        cart.delivery_method = 'shipping'
        cart.shipping_name = 'Someone'
        # missing address / postal code / city
        cart.save()
        with self.assertRaises(api_exceptions.InvalidShippingAddress):
            cart.is_checkout_able()

    def test_checkout_with_articles_and_invalid_postal_code_raises(self):
        user = self.get_user()
        cart = self.get_cart(user=user, item_variants=[1, 2], item_class=Article)
        cart.delivery_method = 'shipping'
        cart.shipping_name = 'Someone'
        cart.shipping_address = 'Carrer Fake, 1'
        cart.shipping_postal_code = '07001'  # Balearic Islands
        cart.shipping_city = 'Palma'
        cart.save()
        with self.assertRaises(api_exceptions.InvalidShippingAddress):
            cart.is_checkout_able()

    def test_checkout_with_articles_and_valid_mainland_shipping_passes(self):
        user = self.get_user()
        cart = self.get_cart(user=user, item_variants=[1, 2], item_class=Article)
        cart.delivery_method = 'shipping'
        cart.shipping_name = 'Someone'
        cart.shipping_address = 'Carrer Fake, 1'
        cart.shipping_postal_code = '08026'
        cart.shipping_city = 'Barcelona'
        cart.save()
        cart.is_checkout_able()


class TestMemberDiscountOnlyForMembers(BaseCartTest):
    """ A discount for the member group must only ever reach the amount
    charged in Stripe for users who are members right now: not guests, not
    logged in non members (also with a code), not expired members. """
    PRICE_CENTS = 2000

    def setUp(self):
        import api.mocks.stripe as stripe_mock
        self.stripe_mock = stripe_mock
        stripe_mock.calls.clear()
        for store in (stripe_mock.Invoice, stripe_mock.InvoiceItem,
                      stripe_mock.Subscription, stripe_mock.PaymentIntent,
                      stripe_mock.Coupon):
            store.objects.clear()
        from django.utils import timezone
        from api.models import Discount
        self.member_group = Group.objects.get(name='ameba_member')
        self.event = Event.objects.create(
            name='Lab', description='Lab activity', is_active=True,
            datetime=timezone.now() + timezone.timedelta(days=10),
            address='Carrer del Chanquete 3, Barcelona'
        )
        self.variant = ItemVariant.objects.create(
            item=self.event, price='20.00', stock=-1
        )
        self.discount = Discount.objects.create(
            name='Socis', value=20, need_code=False, is_single_use=False
        )
        self.discount.groups.add(self.member_group)
        self.discount.items.add(self.event)

    def charged_cents(self, token):
        """ Checkout + payment, then what Stripe would charge: invoice lines
        minus the discount coupon. """
        response = self.checkout(token=token)
        self.assertEqual(response.status_code, status.HTTP_200_OK,
                         response.data)
        response = self.payment(token=token)
        self.assertEqual(response.status_code, status.HTTP_200_OK,
                         response.data)
        invoices = list(self.stripe_mock.Invoice.objects.values())
        self.assertEqual(len(invoices), 1)
        coupons_off = sum(
            kwargs['amount_off'] for name, kwargs in self.stripe_mock.calls
            if name == 'Coupon.create'
        )
        return invoices[0].amount_due - coupons_off

    def make_member(self, user):
        from api.models import Membership
        subscription = Subscription.objects.create(
            name='Soci/a', description='Membership', is_active=True,
            group=self.member_group
        )
        if not user.has_member_profile():
            Member.objects.create(
                user=user, identity_card='12345678A', first_name='Obvious',
                last_name='Lee', phone_number='123456789'
            )
        user.refresh_from_db()
        membership = Membership.objects.create(
            member=user.member, subscription=subscription
        )
        self.assertTrue(user.groups.filter(name='ameba_member').exists())
        return membership

    def test_guest_cart_has_no_member_discount(self):
        response = self._create(props={'item_variant_ids': [self.variant.id]})
        cart = Cart.objects.get(pk=response.data['id'])
        self.assertEqual(cart.amount, self.PRICE_CENTS)
        self.assertEqual(response.data['item_variants'][0]['discount_value'],
                         '')

    def test_guest_cart_attached_at_login_to_non_member_pays_full(self):
        response = self._create(props={'item_variant_ids': [self.variant.id]})
        cart_id = response.data['id']
        user = self.get_user(1)
        token = self.get_token(user).access_token
        # Opening the guest cart while logged in attaches it to the user
        self._get(pk=cart_id, token=token)
        self.assertTrue(Cart.objects.filter(pk=cart_id, user=user).exists())
        self.assertEqual(self.charged_cents(token), self.PRICE_CENTS)
        self.assertFalse(any(
            name == 'Coupon.create' for name, _ in self.stripe_mock.calls
        ))

    def test_member_profile_without_membership_pays_full(self):
        # A member profile alone (no paid membership) is not membership
        user = self.get_user(1, member_profile=True)
        token = self.get_token(user).access_token
        self.get_cart(user=user).item_variants.add(self.variant)
        self.assertEqual(self.charged_cents(token), self.PRICE_CENTS)

    def test_non_member_with_code_of_member_discount_pays_full(self):
        from api.models import Discount, DiscountCode
        code_discount = Discount.objects.create(
            name='Socis code', value=50, need_code=True, is_single_use=False
        )
        code_discount.groups.add(self.member_group)
        code_discount.items.add(self.event)
        code = DiscountCode.objects.create(discount=code_discount)
        user = self.get_user(1)
        token = self.get_token(user).access_token
        self.get_cart(user=user).item_variants.add(self.variant)
        response = self._partial_update(
            pk='current', token=token, props={'discount_code': code.code}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.charged_cents(token), self.PRICE_CENTS)

    def test_member_gets_member_discount(self):
        user = self.get_user(1)
        token = self.get_token(user).access_token
        self.make_member(user)
        self.get_cart(user=user).item_variants.add(self.variant)
        self.assertEqual(self.charged_cents(token), 1600)

    def test_expired_member_pays_full(self):
        from django.utils import timezone
        from api.models import Membership
        from api.tasks.memberships import expire_if_didnt_renew
        user = self.get_user(1)
        token = self.get_token(user).access_token
        membership = self.make_member(user)
        past = timezone.now() - timezone.timedelta(days=400)
        Membership.objects.filter(pk=membership.pk).update(
            starts=past, expires=past + timezone.timedelta(days=365)
        )
        expire_if_didnt_renew.now(membership.id)
        self.assertFalse(user.groups.filter(name='ameba_member').exists())
        self.get_cart(user=user).item_variants.add(self.variant)
        self.assertEqual(self.charged_cents(token), self.PRICE_CENTS)

    def test_membership_expiring_between_checkout_and_payment(self):
        from django.utils import timezone
        from api.models import Membership
        from api.tasks.memberships import expire_if_didnt_renew
        user = self.get_user(1)
        token = self.get_token(user).access_token
        membership = self.make_member(user)
        self.get_cart(user=user).item_variants.add(self.variant)
        self.assertEqual(self.checkout(token=token).status_code,
                         status.HTTP_200_OK)
        # Membership ends after checkout (discounted total shown) ...
        past = timezone.now() - timezone.timedelta(days=400)
        Membership.objects.filter(pk=membership.pk).update(
            starts=past, expires=past + timezone.timedelta(days=365)
        )
        expire_if_didnt_renew.now(membership.id)
        # ... so the payment is refused until a new checkout, which
        # recomputes the total without the member discount
        self.assertEqual(self.payment(token=token).status_code,
                         status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.charged_cents(token), self.PRICE_CENTS)

    def test_web_user_only_pays_full(self):
        user = self.get_user(1)
        token = self.get_token(user).access_token
        self.assertEqual(
            list(user.groups.values_list('name', flat=True)), ['web_user']
        )
        self.get_cart(user=user).item_variants.add(self.variant)
        self.assertEqual(self.charged_cents(token), self.PRICE_CENTS)

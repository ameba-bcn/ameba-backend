from api.tests.interview import TestInterview
from api.tests.current_user import CurrentUserTest
from api.tests.token import TestSessions
from api.tests.user import UserTest
from api.tests.event import (
    TestEvents, TestSavedUserEvents, TestEventMemberDiscount, TestEventTicket
)
from api.tests.qr_generator import TestGenerateEventTicketQr
from api.tests.cart import (
    TestGetCart, TestPatchCart, TestPostCarts, TestCartCheckout,
    TestCartStateFlow, TestRegisterWithCart, TestCartDeliveryMethod,
    TestMemberDiscountOnlyForMembers, TestCartPayment, TestCartAmountRounding
)
from api.tests.activate import TestActivation
from api.tests.recovery import TestRecoveryFlow
from api.tests.subscribe import SubscribeTest
from api.tests.mailgun_unsubscribe import ApiMailgunUnsubscriptionTest
from api.tests.signals import (
    SubscriberSignalsTest, MailgunSignalsTest, ArticleDeliveryEmailContextTest
)
from api.tests.mailgun import TestMailgunApi
from api.tests.item import (
    TestItem, TestItemVariantAmount, TestVoidStaleInvoicesCommand
)
from api.tests.subscriptions import TestSubscription
from api.tests.member_register import FullRegistrationTest
from api.tests.membership import TestSubscriptionPurchase
from api.tests.member import (
    TestMemberProfileDetails, TestMemberAdminChangeView
)
from api.tests.member_project import TestGetMemberProjects
from api.tests.integrations import TestStripeSynchronization
from api.tests.payments import (
    PaymentFlowTest, CheckoutRobustnessTest, WebhookRequestValidationTest,
    TestDiscountUsageOnPayment
)
from api.tests.flows.events import (
    TestSavedUserEvents as TestSavedUserEventsFlow
)
from api.tests.webhooks import TestStripeWebhooks
from api.tests.cache import (
    TestResponseCacheIsolation, TestDiscountChangesInvalidateCache
)
from api.tests.member_monthly_report import (
    MemberMonthlyReportAdminAccessTests,
    MemberMonthlyReportAdminSidebarLinkTests,
    MemberMonthlyReportMonthSelectorTests,
    MemberMonthlySummaryTests,
    MemberMonthlyReportTableTests,
    MemberMonthlyReportCsvExportTests,
    MemberMonthlyReportAllTimeSummaryTests,
    MemberMonthlyReportAllTimeTableTests,
    MemberMonthlyReportAllTimeViewAndCsvTests,
    MemberMonthlyReportStatusAndRenewalColumnTests,
    MemberMonthlyReportSortingTests,
    MemberMonthlyReportCsvSortTests,
)
from unittest import mock

from api import mailgun

# Prevent external requests on tests
mailgun.perform_request = mock.MagicMock()

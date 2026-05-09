from django.urls import path
from .views import PrescriptionUploadView
from .views import PrescriptionSendToStoresView

from .views import PublicPrescriptionListView
from rest_framework.authtoken import views


from .views import (
    StoreRegisterView, StoreLoginView,StoreLogoutView,
    StoreListView, StoreDetailUpdateDeleteView,UserRegisterView, UserLoginView, UserLogoutView,
    UserListView, UserDetailUpdateDeleteView,NearbyPrescriptionsView,LoggedInUserView,GetPrescriptionByIdView,SubmitResponseToUserPrescription,GetResponsesForUserPrescription,DeletePrescriptionResponse, GetResponseByIdViewForUserPrescription,StoreSubmittedResponsesView, StoreSubmittedResponseDetailView,StoreMeView,UpdateResponseStatusAPIView,UserContactNoteUpdateView,StoreContactNoteView,SaveExpoPushTokenView,SaveUserExpoPushTokenView,
    LocationSearchView, ChatInboxView, ChatThreadMessagesView, ChatInitView, ChatAudioUploadView, ChatMessageMediaUploadView,
    RequestStockRefreshView, VerifyStockAPIView,
    UserCancelOrderView, StoreCancelOrderView, StoreUpdateProgressView,
    SubmitRatingView, PendingRatingsView, StoreReviewsView
)
urlpatterns = [
    path('upload/', PrescriptionUploadView.as_view(), name='upload'),
    path('send-prescription-to-stores/', PrescriptionSendToStoresView.as_view(), name='send_prescription_to_stores'),

    path("save-expo-token/", SaveExpoPushTokenView.as_view(), name="save-expo-token"),
    path("user-save-expo-token/", SaveUserExpoPushTokenView.as_view(), name="user-save-expo-token"),

    path('nearby-prescriptions/', NearbyPrescriptionsView.as_view(), name='nearby-prescriptions'),
    path('search-location/', LocationSearchView.as_view(), name='search-location'),
    path('api-token-auth/', views.obtain_auth_token),
    path('me/', LoggedInUserView.as_view(), name='logged-in-user'),
    path("store-me/", StoreMeView.as_view(), name="store-me"),

    path('store/register/', StoreRegisterView.as_view(), name='store_register'),
    path('store/login/', StoreLoginView.as_view(), name='store_login'),
    path('store/logout/', StoreLogoutView.as_view(), name='store_logout'),

    path('stores/', StoreListView.as_view(), name='store_list'),
    path('store/<int:pk>/', StoreDetailUpdateDeleteView.as_view(), name='store_detail'),
    path('user/register/', UserRegisterView.as_view(), name='user_register'),
    path('user/login/', UserLoginView.as_view(), name='user_login'),
    path('user/logout/', UserLogoutView.as_view(), name='user_logout'),

    path('users/', UserListView.as_view(), name='user_list'),
    path('user/<int:pk>/', UserDetailUpdateDeleteView.as_view(), name='user_detail'),
    path('prescriptions/', PublicPrescriptionListView.as_view(), name='public_prescriptions'),
    path('prescription/<int:id>/', GetPrescriptionByIdView.as_view(), name='get-prescription-by-id'),
    path('user/<int:user_id>/send-response/', SubmitResponseToUserPrescription.as_view(), name='submit-response-to-user'),

    # ✅ Specific sub-paths MUST come before generic responses/<int>/
    path('responses/delete/<int:response_id>/', DeletePrescriptionResponse.as_view(), name='delete_prescription_response'),
    path('responses/<int:response_id>/status/', UpdateResponseStatusAPIView.as_view(), name='update_response_status'),
    path('responses/<int:response_id>/user-contact-note/', UserContactNoteUpdateView.as_view(), name='user_contact_note'),
    path('responses/<int:response_id>/store-contact-note/', StoreContactNoteView.as_view(), name='store-contact-note'),
    path('responses/<int:response_id>/refresh-request/', RequestStockRefreshView.as_view(), name='request_stock_refresh'),
    path('responses/<int:response_id>/verify-stock/', VerifyStockAPIView.as_view(), name='verify_stock'),
    path('responses/<int:response_id>/cancel/', UserCancelOrderView.as_view(), name='user_cancel_order'),
    path('responses/<int:response_id>/store-cancel/', StoreCancelOrderView.as_view(), name='store_cancel_order'),
    path('responses/<int:response_id>/progress/', StoreUpdateProgressView.as_view(), name='store_update_progress'),

    # Generic: used by user to list their responses
    path('responses/<int:user_id>/', GetResponsesForUserPrescription.as_view(), name='get_responses_for_user'),

    path('response/<int:response_id>/',  GetResponseByIdViewForUserPrescription.as_view(), name='get_response_by_id'),
    path('store/my-responses/', StoreSubmittedResponsesView.as_view(), name='store_submitted_responses'),
    path('store/my-responses/<int:id>/', StoreSubmittedResponseDetailView.as_view(), name='store_response_detail'),

    path('chat/inbox/', ChatInboxView.as_view(), name='chat_inbox'),
    path('chat/<int:thread_id>/messages/', ChatThreadMessagesView.as_view(), name='chat_messages'),
    path('chat/<int:thread_id>/upload-audio/', ChatAudioUploadView.as_view(), name='chat_audio_upload'),
    path('chat/<int:thread_id>/upload-media/', ChatMessageMediaUploadView.as_view(), name='chat_media_upload'),
    path('chat/init/', ChatInitView.as_view(), name='chat_init'),
    
    path('ratings/submit/', SubmitRatingView.as_view(), name='submit_rating'),
    path('ratings/pending/', PendingRatingsView.as_view(), name='pending_ratings'),
    path('ratings/store/<int:store_id>/', StoreReviewsView.as_view(), name='store_reviews'),
]

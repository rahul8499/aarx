# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework.parsers import MultiPartParser, FormParser
# from .serializers import PrescriptionSerializer
# from .models import Prescription

# class PrescriptionUploadView(APIView):
#     parser_classes = [MultiPartParser, FormParser]

#     def post(self, request, *args, **kwargs):
#         serializer = PrescriptionSerializer(data=request.data)
#         if serializer.is_valid():
#             serializer.save()
#             return Response(serializer.data, status=201)
#         return Response(serializer.errors, status=400)
from collections import defaultdict
from django.db import transaction
from django.db.models import F
from decimal import Decimal, InvalidOperation
from datetime import datetime, timedelta
from django.utils.timezone import make_aware, is_naive
from django.db.models import Q, Exists, OuterRef, Subquery, IntegerField
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.measure import D
from django.contrib.gis.geos import Point
import math

from .models import Store,PrescriptionResponseMedicine, Rating
from .models import PrescriptionTargetStore
from .models import ReportNote
from .models import StoreReportNote

from .serializers import StoreSerializer, StoreLoginSerializer
from rest_framework.authtoken.models import Token
from django.utils.dateparse import parse_datetime
# Notifications are sent via Celery tasks (see prescription/tasks.py)

from rest_framework import status
from rest_framework.generics import RetrieveAPIView
from .serializers import StoreMeSerializer,StoreMeUpdateSerializer
from rest_framework.parsers import JSONParser
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
import uuid
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from .serializers import PrescriptionSerializer, PrescriptionResponseSerializer, RatingSerializer
# from .models import Prescription,
from .models import Prescription, PrescriptionResponse  # Make sure to import both models

from rest_framework import generics, filters
from django_filters.rest_framework import DjangoFilterBackend
from .models import Store
from .serializers import StoreSerializer
from asgiref.sync import async_to_sync
from rest_framework.permissions import IsAuthenticated
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import AuthenticationFailed, NotFound
from rest_framework.authentication import BaseAuthentication
from .models import User  # add this
from .serializers import UserSerializer, UserLoginSerializer  # add this
from django.contrib.auth.hashers import make_password
from django.contrib.auth.hashers import check_password
from rest_framework.permissions import AllowAny
from rest_framework.permissions import IsAuthenticated
from rest_framework.authentication import TokenAuthentication
from .authentication import StoreTokenAuthentication, UserTokenAuthentication
from rest_framework.pagination import PageNumberPagination
from django.core.cache import cache
from rest_framework.throttling import UserRateThrottle
import requests
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderServiceError
from geopy.extra.rate_limiter import RateLimiter
import json
import os
from django.utils.dateparse import parse_date
from django.utils import timezone  # ✅ required
from django.core.exceptions import ValidationError
from django.core.files import File
import logging
import httpx
import asyncio
from asgiref.sync import async_to_sync
from .models import ChatThread, ChatMessage
from .serializers import ChatThreadSerializer, ChatMessageSerializer
from rest_framework.pagination import PageNumberPagination
logger = logging.getLogger(__name__)

def haversine(lat1, lon1, lat2, lon2):
    # Calculate distance between two lat/lon points in km
    R = 6371  # Earth radius in km

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)

    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = math.sin(delta_phi / 2) ** 2 + \
        math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c
# class CustomPagination(PageNumberPagination):
#     page_size = 10  # Default page size
#     page_size_query_param = 'page_size'
#     max_page_size = 100
class CustomPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100

    def get_paginated_response(self, data):
        return Response({
            'total': self.page.paginator.count,
            'page': self.page.number,
            'page_size': self.get_page_size(self.request),
            'total_pages': math.ceil(self.page.paginator.count / self.get_page_size(self.request)),
            'results': data
        })
def calculate_distance(lat1, lon1, lat2, lon2):
    try:
        # 🛡️ Global Robustness: Force all inputs to float to prevent TypeErrors
        lat1 = float(lat1) if lat1 is not None else 0
        lon1 = float(lon1) if lon1 is not None else 0
        lat2 = float(lat2) if lat2 is not None else 0
        lon2 = float(lon2) if lon2 is not None else 0
    except (ValueError, TypeError):
        return 0

    R = 6371  # Earth radius in km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat/2) ** 2 +
        math.cos(math.radians(lat1)) *
        math.cos(math.radians(lat2)) *
        math.sin(dlon/2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    distance = R * c
    return distance
# class PrescriptionUploadView(APIView):
#     authentication_classes = [UserTokenAuthentication]
#     permission_classes = [IsAuthenticated]  # Ensure user is authenticated
#     parser_classes = [MultiPartParser, FormParser]

#     def post(self, request, *args, **kwargs):
#         user = request.user


#         # Create a serializer instance with the data from the request
#         serializer = PrescriptionSerializer(data=request.data)

#         if serializer.is_valid():
#             # Save the prescription and associate it with the logged-in user
#             prescription = serializer.save(user=user)

#             # Get uploaded prescription latitude and longitude
#             lat = serializer.validated_data.get('latitude')
#             lon = serializer.validated_data.get('longitude')

#             # Find all stores within 2 km
#             nearby_stores = []
#             all_stores = Store.objects.filter(is_active=True, is_verified=True)

#             for store in all_stores:
#                 if store.latitude and store.longitude:
#                     distance = calculate_distance(lat, lon, store.latitude, store.longitude)
#                     if distance <= 10:
#                         nearby_stores.append(store)
#                         if store.expo_push_token:
#                             send_expo_push_notification(
#                                 store.expo_push_token,
#                                 "New Emergency Prescription!",
#                                 f"A new emergency prescription was uploaded {round(distance, 2)} km away.",
#                                 {"prescription_id": prescription.id, "type": "NEW_PRESCRIPTION"}
#                             )

#             # Serialize the nearby stores data
#             stores_data = StoreSerializer(nearby_stores, many=True).data

#             # Return the response with the prescription data and nearby stores
#             return Response({
#                 "prescription": serializer.data,  # Full prescription data
#                 "prescription_id": prescription.id,  # Correct variable name here
#                 "nearby_stores": stores_data
#             }, status=201)

#         # If serializer is not valid, return error responses
#         return Response(serializer.errors, status=400)

class PrescriptionUploadView(APIView):
    authentication_classes = [UserTokenAuthentication]
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, *args, **kwargs):
        user = request.user

        # Get emergency flag from request
        emergency = request.data.get('emergency', 'false').lower() == 'true'

        # Validate and save prescription
        serializer = PrescriptionSerializer(data=request.data)

        if serializer.is_valid():
            status_val = 'emergency' if emergency else 'normal'
            prescription = serializer.save(user=user, status=status_val)

            response_data = {
                "prescription": serializer.data,
                "prescription_id": prescription.id,
            }

            lat = serializer.validated_data.get('latitude')
            lon = serializer.validated_data.get('longitude')

            if lat is not None and lon is not None:
                # Find nearby stores within 10 km
                nearby_stores = []
                all_stores = Store.objects.filter(is_active=True)

                for store in all_stores:
                    if store.latitude and store.longitude and lat is not None and lon is not None:
                        distance = calculate_distance(lat, lon, store.latitude, store.longitude)
                        if distance <= 10:
                            nearby_stores.append(store)
                            # ✅ signal handles store notification via Celery
                            
                            # 🚀 Real-time WebSocket transmission directly to Store UI

                            
                            ws_data = serializer.data.copy()
                            if distance < 1:
                                ws_data['distance_km'] = f"{round(distance * 1000)} meters"
                            else:
                                ws_data['distance_km'] = f"{round(distance, 2)} km"
                            ws_data['store_latitude'] = store.latitude
                            ws_data['store_longitude'] = store.longitude
                            ws_data['store_address'] = store.address
                            ws_data['has_responded'] = False
                            
                            channel_layer = get_channel_layer()
                            async_to_sync(channel_layer.group_send)(
                                f"store_{store.id}_fulfillment",
                                {
                                    "type": "fulfillment_update",
                                    "event_id": str(uuid.uuid4()),
                                    "seq": prescription.id,
                                    "action": "new_prescription",
                                    "data": ws_data
                                }
                            )

                stores_data = StoreSerializer(nearby_stores, many=True).data
                if emergency:
                    response_data["nearby_stores"] = stores_data

                # 🗑️ Cache Invalidation: Clear nearby stores' cache so they see this new prescription instantly
                try:
                    from django.core.cache import cache
                    today_str = timezone.now().date().isoformat()
                    for store in nearby_stores:
                        geo_prefix = store.geohash[:4] if store.geohash else f"{round(float(store.latitude),2)}_{round(float(store.longitude),2)}"
                        # Clear all pages for this store's area
                        for pg in range(1, 6):
                            cache.delete(f"nearby_rx:store_{store.id}:{geo_prefix}:{today_str}:page_{pg}")
                except Exception:
                    pass  # Cache clear failure should never block the response

            return Response(response_data, status=201)

        return Response(serializer.errors, status=400)



class PrescriptionSendToStoresView(APIView):
    authentication_classes = [UserTokenAuthentication]
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        user = request.user
        image = request.data.get('image')
        store_ids = request.data.getlist('store_ids')  # list of store IDs
        latitude_str = request.data.get('latitude')
        longitude_str = request.data.get('longitude')
        user_address = request.data.get('user_address', '')

        if not image or not store_ids:
            return Response({"error": "Image and store_ids are required"}, status=400)

        # 🛡️ STEP 1: Safe conversion with explicit error handling
        try:
            latitude = float(latitude_str) if latitude_str else None
            longitude = float(longitude_str) if longitude_str else None
        except (ValueError, TypeError):
            return Response({"error": "Invalid latitude/longitude format"}, status=400)

        # Save prescription
        prescription = Prescription.objects.create(
            user=user,
            image=image,
            latitude=latitude,
            longitude=longitude,
            user_address=user_address,
            status='emergency'  # ✅ yeh line add karo

        )

        # Link to stores

        
        serializer = PrescriptionSerializer(prescription)
        channel_layer = get_channel_layer()
        
        for store_id in store_ids:
            try:
                store = Store.objects.get(id=store_id)
                PrescriptionTargetStore.objects.create(prescription=prescription, store=store)
                # ✅ signal handles targeted store notification via Celery
                
                # 🚀 Real-time WebSocket transmission directly to Store UI for instant alerts
                dist = calculate_distance(latitude, longitude, store.latitude, store.longitude) if latitude and longitude and store.latitude and store.longitude else 0

                ws_data = serializer.data.copy()
                if dist < 1:
                    ws_data['distance_km'] = f"{round(dist * 1000)} meters"
                else:
                    ws_data['distance_km'] = f"{round(dist, 2)} km"
                ws_data['store_latitude'] = store.latitude
                ws_data['store_longitude'] = store.longitude
                ws_data['store_address'] = store.address
                ws_data['has_responded'] = False
                
                async_to_sync(channel_layer.group_send)(
                    f"store_{store.id}_fulfillment",
                    {
                        "type": "fulfillment_update",
                        "event_id": str(uuid.uuid4()),
                        "seq": prescription.id,
                        "action": "new_prescription",
                        "data": ws_data
                    }
                )
            except Store.DoesNotExist:
                continue  # skip invalid store ID

        return Response({"message": "Prescription sent to selected stores."}, status=status.HTTP_201_CREATED)
class GetPrescriptionByIdView(APIView):
    authentication_classes = [StoreTokenAuthentication]  # Use appropriate authentication
    permission_classes = [IsAuthenticated]  # Ensure user is authenticated

    def get(self, request, *args, **kwargs):
        user = request.user
        print(user)

        prescription_id = kwargs.get('id')
        print(f"Requested Prescription ID: {prescription_id}")

        try:
            # Get the prescription instance based on the ID
            prescription = Prescription.objects.get(id=prescription_id)
        except Prescription.DoesNotExist:
            raise NotFound({"error": "Prescription not found."})

        # Serialize the prescription data and return it
        prescription_data = PrescriptionSerializer(prescription).data

        return Response({
            "prescription": prescription_data
        }, status=200)



class SubmitResponseToUserPrescription(APIView):
    authentication_classes = [StoreTokenAuthentication]  # Your auth class
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        store = request.user  # Store instance authenticated by token
        target_user_id = kwargs.get('user_id')
        response_text = request.data.get('response_text')
        image = request.FILES.get('image')

        if not store.is_active:
             return Response({"error": "Store is not active."}, status=403)
    #  if not store.is_verified or not store.is_active:
    #          return Response({"error": "Store is not verified or not active."}, status=403)



        try:
            target_user = User.objects.get(id=target_user_id)
        except User.DoesNotExist:
            return Response({"error": "Target user not found."}, status=404)

        # try:
        #     prescription = Prescription.objects.filter(user=target_user).latest('uploaded_at')
        # except Prescription.DoesNotExist:
        #     return Response({"error": "No prescription found for this user."}, status=404)
        prescription_id = request.data.get('prescription_id')
        print("prescription_id--",prescription_id)
        if not prescription_id:
            return Response({"error": "prescription_id is required."}, status=400)

        try:
            prescription = Prescription.objects.get(id=prescription_id, user=target_user)
        except Prescription.DoesNotExist:
            return Response({"error": "Prescription not found for this user."}, status=404)


        total_amount = None
        if 'total_amount' in request.data:
            total_amount_input = request.data.get('total_amount')
            try:
                total_amount = Decimal(total_amount_input)
            except InvalidOperation:
                return Response({"error": "Invalid total_amount format."}, status=400)

        # Extract user's lat/lng from the latest prescription
        user_lat = getattr(prescription, 'latitude', None)
        user_lng = getattr(prescription, 'longitude', None)

        store_lat = store.latitude
        store_lng = store.longitude

        distance_km = None
        distance_display = None

        if user_lat is not None and user_lng is not None and store_lat and store_lng:
            distance_km = haversine(float(user_lat), float(user_lng), float(store_lat), float(store_lng))
            if distance_km < 1:
                distance_meters = round(distance_km * 1000)
                distance_display = f"{distance_meters} meters"

            else:
                distance_display = f"{round(distance_km, 2)} km"








        print("distance_display",distance_display )

        quotation_scenario = request.data.get('quotation_scenario')

        response = PrescriptionResponse.objects.create(
            prescription=prescription,
            store=store,
            user=target_user,
            response_text=response_text,
            # image=image,
            store_name=store.name,
            store_contact=store.mobile,
            store_latitude=store_lat,
            store_longitude=store_lng,
            store_address=store.address,
            total_amount=total_amount,
            distance_km=Decimal(str(round(distance_km, 2))) if distance_km is not None else None,
            quotation_scenario=quotation_scenario
            # distance_km=distance_display
        )
        if prescription.image and os.path.isfile(prescription.image.path):
          with open(prescription.image.path, 'rb') as f:
            response.image.save(os.path.basename(prescription.image.name), File(f), save=False)

          response.save()


        medicines_data = request.data.get('medicines', [])

        if isinstance(medicines_data, str):
            try:
                medicines_data = json.loads(medicines_data)
            except json.JSONDecodeError:
                medicines_data = []

        # 🛡️ Safety Hub: Validate that at least ONE item is available
        has_at_least_one_available = any(med.get('is_available', True) for med in medicines_data if isinstance(med, dict))

        if not has_at_least_one_available:
            # We don't delete the response yet as they might want to re-try, or we can just fail hard
            response.delete()
            return Response({"error": "Stockout: At least one medicine must be available to send a quote."}, status=400)

        response.stock_verified_at = timezone.now()
        response.save()

        for med_data in medicines_data:
            if not isinstance(med_data, dict):
                continue

            med_name = med_data.get('medicine_name')
            price_raw = med_data.get('price')
            med_brand = med_data.get('medicine_brand')
            med_type = med_data.get('medicine_type', 'brand')
            is_avail = med_data.get('is_available')
            if is_avail is None:
                is_avail = True
            else:
                is_avail = bool(is_avail)

            if not med_name or price_raw is None:
                continue
            try:
                price = Decimal(price_raw)
            except InvalidOperation:
                price = None

            if price is not None:
                PrescriptionResponseMedicine.objects.create(
                    response=response,
                    medicine_name=med_name,
                    price=price,
                    medicine_type=med_type,
                    is_available=is_avail,
                    medicine_brand=med_brand
                )





        # ✅ signal handles user notification via Celery on PrescriptionResponse creation
        
        # ⚡ Real-Time WebSocket Broadcast
        from .serializers import PrescriptionResponseSerializer
        serializer = PrescriptionResponseSerializer(response)
        _eid = str(uuid.uuid4())
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f"user_{target_user.id}_fulfillment",
            {
                "type": "fulfillment_update",
                "event_id": _eid,
                "seq": response.response_version,
                "action": "new_offer",
                "data": serializer.data
            }
        )
        try:
            from .models import WSEventLog
            WSEventLog.objects.create(
                event_id=_eid, event_type='new_offer',
                user_id=target_user.id, response_id=response.id,
                payload={"action": "new_offer", "response_id": response.id, "seq": response.response_version}
            )
        except Exception:
            pass

        return Response({
            "message": "Response submitted successfully.",
            "response": serializer.data
        }, status=201)

class VerifyStockAPIView(APIView):
    authentication_classes = [StoreTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, response_id):
        # NOTE: response_id here is actually the Prescription ID
        # (from NearbyPrescriptionsView, item.id = prescription.id)
        try:
            response = PrescriptionResponse.objects.select_related('user', 'store').get(
                prescription_id=response_id, store=request.user
            )

            if response.is_locked:
                return Response({"error": "Order is already locked."}, status=400)

            # ✅ Update stock freshness AND clear the refresh request
            response.stock_verified_at = timezone.now()
            response.is_unresponsive = False
            response.last_refresh_requested_at = None  # ← Clear the banner
            response.save()

            # ⚡ Real-Time WebSocket Broadcast
            _eid = str(uuid.uuid4())
            channel_layer = get_channel_layer()
            async_to_sync(channel_layer.group_send)(
                f"user_{response.user.id}_fulfillment",
                {
                    "type": "fulfillment_update",
                    "event_id": _eid,
                    "seq": response.response_version,
                    "action": "status_change",
                    "data": {
                        "response_id": response.id,
                        "stock_verified_at": response.stock_verified_at.isoformat(),
                        "is_unresponsive": response.is_unresponsive,
                        "last_refresh_requested_at": response.last_refresh_requested_at,
                    }
                }
            )
            try:
                from .models import WSEventLog
                WSEventLog.objects.create(
                    event_id=_eid, event_type='stock_verified',
                    user_id=response.user.id, response_id=response.id,
                    payload={"response_id": response.id, "seq": response.response_version}
                )
            except Exception:
                pass

            # Notify user that stock verification is complete
            if response.user.expo_push_token:
                from .utils.notifications import send_push_notification
                send_push_notification(
                    response.user.expo_push_token,
                    title="✅ Stock Re-verified!",
                    body=f"{response.store.name} just verified their stock. The offer is ready for you to accept.",
                    data={"response_id": response.id, "type": "STOCK_VERIFIED"}
                )

            return Response({
                "message": "Stock successfully verified.",
                "stock_verified_at": response.stock_verified_at
            }, status=200)

        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Response not found for this prescription."}, status=404)

class RequestStockRefreshView(APIView):
    authentication_classes = [UserTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, response_id):
        # 🛡️ Loop Closure: The patient triggers a re-verification request
        try:
            with transaction.atomic():
                response = PrescriptionResponse.objects.select_for_update().get(id=response_id)
                
                # 🛑 Rate Limit Check: 1 request every 5 minutes
                if response.last_refresh_requested_at:
                    time_since = timezone.now() - response.last_refresh_requested_at
                    if time_since.total_seconds() < 300: # 5 minutes
                        return Response({
                            "error": "Refresh already requested recently.",
                            "cooldown_seconds": 300 - int(time_since.total_seconds())
                        }, status=429)

                response.last_refresh_requested_at = timezone.now()
                response.save()

                # ⚡ Real-Time WebSocket Broadcast
                _eid = str(uuid.uuid4())
                channel_layer = get_channel_layer()
                async_to_sync(channel_layer.group_send)(
                    f"user_{response.user.id}_fulfillment",
                    {
                        "type": "fulfillment_update",
                        "event_id": _eid,
                        "seq": response.response_version,
                        "data": {
                            "response_id": response.id,
                            "last_refresh_requested_at": response.last_refresh_requested_at.isoformat(),
                        }
                    }
                )
                try:
                    from .models import WSEventLog
                    WSEventLog.objects.create(
                        event_id=_eid, event_type='refresh_requested',
                        user_id=response.user.id, response_id=response.id,
                        payload={"response_id": response.id, "seq": response.response_version}
                    )
                except Exception:
                    pass

                # 🔔 Notify Pharmacist
                from .tasks import send_push_task, enforce_pharmacist_accountability
                if response.store and response.store.expo_push_token:
                    send_push_task.delay(
                        response.store.expo_push_token,
                        title="🔄 Stock Refresh Requested",
                        body=f"Patient is interested in your quote for Prescription #{response.prescription_id} but needs fresh verification. Please update stock status within 10 mins.",
                        data={"response_id": response_id, "type": "REFRESH_REQUEST"}
                    )
                
                # ⏲️ Accountability Task: Check back in 10 minutes
                enforce_pharmacist_accountability.apply_async((response_id,), countdown=600)

                # 🚀 Fast WS Update to Store: Pharmacist Accountability Wait Loop
                channel_layer = get_channel_layer()
                async_to_sync(channel_layer.group_send)(
                    f"store_{response.store.id}_fulfillment",
                    {
                        "type": "fulfillment_update",
                        "event_id": str(uuid.uuid4()),
                        "seq": response.response_version,
                        "action": "refresh_request",
                        "data": {
                            "response_id": response.id,
                            "last_refresh_requested_at": response.last_refresh_requested_at.isoformat() if response.last_refresh_requested_at else None,
                            "is_unresponsive": response.is_unresponsive,
                            "total_amount": str(response.total_amount) if response.total_amount else None,
                            "quotation_scenario": response.quotation_scenario,
                            "distance_km": float(response.distance_km) if response.distance_km else None
                        }
                    }
                )

                return Response({"message": "Stock refresh requested successfully."}, status=200)

        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Response not found"}, status=404)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 🚦 CANCEL ORDER FLOW — Zomato-style
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class UserCancelOrderView(APIView):
    """
    User cancels their order.
    Rules:
      PENDING   → Free cancel (dismissed)
      ACCEPTED  → Free if < 5 min, else warning (still allowed)
      PROCESSING → Allowed with mandatory reason
      LOCKED    → Blocked (walk-in only: contact store)
      COMPLETED → Blocked
    """
    authentication_classes = [UserTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, response_id):
        reason = request.data.get('reason', '')

        try:
            with transaction.atomic():
                response = PrescriptionResponse.objects.select_for_update().get(
                    id=response_id, user=request.user
                )

                status = response.user_status

                # ❌ LOCKED — block (unless walk-in)
                if status == 'locked':
                    if response.delivery_option == 'walk_in':
                        # Walk-in: user just doesn't show up — soft cancel allowed
                        pass
                    else:
                        return Response({
                            "error": "Order cannot be cancelled at this stage. Please contact the store.",
                            "contact": response.store_contact
                        }, status=400)

                # ❌ COMPLETED
                if status == 'completed':
                    return Response({"error": "Completed orders cannot be cancelled."}, status=400)

                # ⚠️ PROCESSING — reason mandatory
                if status == 'processing' and not reason:
                    return Response({
                        "error": "reason_required",
                        "message": "Order is being processed. Please provide a reason for cancellation."
                    }, status=400)

                # ⚠️ ACCEPTED — check 5-min grace period
                grace_expired = False
                if status == 'accepted' and response.accepted_at:
                    elapsed = (timezone.now() - response.accepted_at).total_seconds()
                    if elapsed > 300:  # 5 minutes
                        grace_expired = True

                # ✅ Cancel the order
                response.user_status = 'cancelled'
                response.cancelled_by = 'user'
                response.cancel_reason = reason or ('Cancelled during grace period' if not grace_expired else reason)
                response.save(user_context=request.user)

                # ⚡ Real-Time WebSocket Broadcast
                _eid = str(uuid.uuid4())
                channel_layer = get_channel_layer()
                async_to_sync(channel_layer.group_send)(
                    f"user_{response.user.id}_fulfillment",
                    {
                        "type": "fulfillment_update",
                        "event_id": _eid,
                        "seq": response.response_version,
                        "data": {
                            "response_id": response.id,
                            "user_status": response.user_status,
                            "cancelled_by": response.cancelled_by,
                            "cancel_reason": response.cancel_reason,
                        }
                    }
                )
                try:
                    from .models import WSEventLog
                    WSEventLog.objects.create(
                        event_id=_eid, event_type='user_cancelled',
                        user_id=response.user.id, response_id=response.id,
                        payload={"user_status": response.user_status, "seq": response.response_version}
                    )
                except Exception:
                    pass

                # 🔔 Notify store
                if response.store and response.store.expo_push_token:
                    from .tasks import send_push_task
                    send_push_task.delay(
                        response.store.expo_push_token,
                        title="❌ Order Cancelled by Patient",
                        body=f"Patient cancelled order for Prescription #{response.prescription_id}." + (f" Reason: {reason}" if reason else ""),
                        data={"response_id": response_id, "type": "ORDER_CANCELLED_BY_USER"}
                    )

                return Response({
                    "message": "Order cancelled successfully.",
                    "grace_expired": grace_expired,
                    "cancelled_by": "user"
                }, status=200)

        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Response not found."}, status=404)


class StoreCancelOrderView(APIView):
    """
    Store cancels the order.
    Rules:
      ACCEPTED/PROCESSING → Allowed with mandatory reason
      LOCKED              → Rare, allowed with strong reason
      COMPLETED           → Blocked
    """
    authentication_classes = [StoreTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, response_id):
        reason = request.data.get('reason', '').strip()

        if not reason:
            return Response({
                "error": "Reason is mandatory for cancellation.",
            }, status=400)

        try:
            with transaction.atomic():
                # 🧠 Smart Lookup: Check if ID is Response ID or Prescription ID
                response = PrescriptionResponse.objects.select_for_update().filter(
                    Q(id=response_id) | Q(prescription_id=response_id, store=request.user),
                    store=request.user
                ).first()

                if not response:
                    # 🚀 Edge Case: Pharmacist wants to cancel/dismiss before quoting
                    # We create a 'dismissed' entry so they don't see it again.
                    from .models import Prescription
                    prescription = Prescription.objects.get(id=response_id)
                    response = PrescriptionResponse.objects.create(
                        prescription=prescription,
                        store=request.user,
                        user=prescription.user,
                        user_status='dismissed', # or 'rejected'
                        cancelled_by='store',
                        cancel_reason=reason,
                        store_name=request.user.name,
                        store_contact=request.user.mobile
                    )
                    return Response({"message": "Enquiry dismissed successfully."}, status=200)

                status = response.user_status

                # ❌ COMPLETED
                if status == 'completed':
                    return Response({"error": "Completed orders cannot be cancelled."}, status=400)

                # ✅ Cancel
                response.user_status = 'cancelled'
                response.cancelled_by = 'store'
                response.cancel_reason = reason
                response.save(user_context=request.user)

                # ⚡ Real-Time WebSocket Broadcast
                _eid = str(uuid.uuid4())
                channel_layer = get_channel_layer()
                async_to_sync(channel_layer.group_send)(
                    f"user_{response.user.id}_fulfillment",
                    {
                        "type": "fulfillment_update",
                        "event_id": _eid,
                        "seq": response.response_version,
                        "data": {
                            "response_id": response.id,
                            "user_status": response.user_status,
                            "cancelled_by": response.cancelled_by,
                            "cancel_reason": response.cancel_reason,
                        }
                    }
                )
                try:
                    from .models import WSEventLog
                    WSEventLog.objects.create(
                        event_id=_eid, event_type='store_cancelled',
                        user_id=response.user.id, response_id=response.id,
                        payload={"user_status": response.user_status, "seq": response.response_version}
                    )
                except Exception:
                    pass

                # 🔔 Notify user
                if response.user and response.user.expo_push_token:
                    from .tasks import send_push_task
                    send_push_task.delay(
                        response.user.expo_push_token,
                        title="⚠️ Order Cancelled by Store",
                        body=f"{response.store_name} cancelled your order. Reason: {reason}",
                        data={"response_id": response_id, "type": "ORDER_CANCELLED_BY_STORE"}
                    )

                return Response({
                    "message": "Order cancelled successfully.",
                    "cancelled_by": "store",
                    "reason": reason
                }, status=200)

        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Response not found."}, status=404)


# class StoreUpdateProgressView(APIView):
#     """
#     Store updates order progress:
#       action=start_processing → is_processing_started = True
#       action=mark_packed      → is_packed = True
#       action=mark_locked      → user_status = locked (almost irreversible)
#       action=mark_completed   → user_status = completed
#     """
#     authentication_classes = [StoreTokenAuthentication]
#     permission_classes = [IsAuthenticated]

#     def post(self, request, response_id):
#         action = request.data.get('action')
#         VALID_ACTIONS = ['start_processing', 'mark_packed', 'mark_locked', 'mark_completed']

#         if action not in VALID_ACTIONS:
#             return Response({"error": f"Invalid action. Choose from: {VALID_ACTIONS}"}, status=400)

#         try:
#             with transaction.atomic():
#                 # 🧠 Smart Lookup: Response ID or Prescription ID
#                 response = PrescriptionResponse.objects.select_for_update().filter(
#                     Q(id=response_id) | Q(prescription_id=response_id),
#                     store=request.user
#                 ).first()

#                 if not response:
#                     return Response({"error": "Order response not found."}, status=404)

#                 # State mapping for FSM
#                 if action == 'start_processing':
#                     response.is_processing_started = True
#                     response.user_status = 'processing'
#                 elif action == 'mark_packed':
#                     response.is_packed = True
#                 elif action == 'mark_locked':
#                     response.user_status = 'locked'
#                 elif action == 'mark_completed':
#                     response.user_status = 'completed'

#                 response.save(user_context=request.user) # 🛡️ Triggers FSM validation in models.py
            
#             # ✅ FIXED: Broadcast OUTSIDE transaction so DB lock releases BEFORE
#             # network I/O. Critical for PgBouncer transaction mode — prevents
#             # WS disconnect on rapid clicks.
#             self._broadcast_to_user(response, action)

#             # 🔔 Notifications (Async via Celery)
#             self._send_progress_notifications(response, action)

#             return Response({
#                 "message": f"Action '{action}' applied successfully.",
#                 "user_status": response.user_status,
#                 "is_processing_started": response.is_processing_started,
#                 "is_packed": response.is_packed,
#                 "is_locked": response.is_locked,
#             }, status=200)

#         except ValidationError as e:
#             return Response({"error": str(e.message if hasattr(e, 'message') else e)}, status=400)
#         except Exception as e:
#             import traceback
#             tb = traceback.format_exc()
#             print(tb)
#             return Response({"error": f"Unexpected error: {str(e)}\n\n{tb}"}, status=500)


#     def _broadcast_to_user(self, response, action):
#         """Broadcast progress update to user via WebSocket and log the event."""
#         _eid = str(uuid.uuid4())
#         channel_layer = get_channel_layer()
#         async_to_sync(channel_layer.group_send)(
#             f"user_{response.user.id}_fulfillment",
#             {
#                 "type": "fulfillment_update",
#                 "event_id": _eid,
#                 "seq": response.response_version,
#                 "action": action,
#                 "data": {
#                     "response_id": response.id,
#                     "user_status": response.user_status,
#                     "is_processing_started": response.is_processing_started,
#                     "is_packed": response.is_packed,
#                     "is_locked": response.is_locked,
#                     "updated_at": response.updated_at.isoformat()
#                 }
#             }
#         )
#         try:
#             from .models import WSEventLog
#             WSEventLog.objects.create(
#                 event_id=_eid, event_type='progress_update',
#                 user_id=response.user.id, response_id=response.id,
#                 payload={"action": action, "user_status": response.user_status, "seq": response.response_version}
#             )
#         except Exception: pass

#     def _send_progress_notifications(self, response, action):
#         """Send push notifications for specific progress milestones."""
#         if action in ('mark_locked', 'mark_completed') and response.user.expo_push_token:
#             from .tasks import send_push_task
#             msgs = {
#                 'mark_locked': ("🚀 Order Ready!", f"Your medicine is ready at {response.store_name}!"),
#                 'mark_completed': ("✅ Order Completed", f"Your order from {response.store_name} is complete."),
#             }
#             title, body = msgs[action]
#             send_push_task.delay(
#                 response.user.expo_push_token, title=title, body=body,
#                 data={"response_id": response.id, "type": action.upper()}
#             )

class StoreUpdateProgressView(APIView):
    """
    Store updates order progress:
      action=start_processing → is_processing_started = True
      action=mark_packed      → is_packed = True
      action=mark_locked      → user_status = locked (almost irreversible)
      action=mark_completed   → user_status = completed
    """
    authentication_classes = [StoreTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, response_id):
        action = request.data.get('action')
        VALID_ACTIONS = ['start_processing', 'mark_packed', 'mark_locked', 'mark_completed']

        if action not in VALID_ACTIONS:
            return Response({"error": f"Invalid action. Choose from: {VALID_ACTIONS}"}, status=400)

        try:
            with transaction.atomic():
                # 🧠 Smart Lookup: Try Response ID first, then fallback to Prescription ID
                response = PrescriptionResponse.objects.select_for_update().filter(
                    Q(id=response_id) | Q(prescription_id=response_id),
                    store=request.user
                ).first()

                if not response:
                    return Response({"error": "Order response not found."}, status=404)

                if response.user_status in ('cancelled', 'completed'):
                    return Response({"error": "Cannot update a cancelled or completed order."}, status=400)

                if action == 'start_processing':
                    response.is_processing_started = True
                    response.user_status = 'processing'

                elif action == 'mark_packed':
                    response.is_packed = True

                elif action == 'mark_locked':
                    if response.delivery_option == 'online':
                        response.user_status = 'out_for_delivery'
                    else:
                        response.user_status = 'locked'
                    
                    response.is_locked = True
                    response.locked_at = timezone.now()

                elif action == 'mark_completed':
                    response.user_status = 'completed'

                response.save()
                
                # 💥 INVALIDATE CACHE for this store
                from django.core.cache import cache
                try:
                    cache.incr(f"store_{request.user.id}_cache_version")
                except ValueError:
                    cache.set(f"store_{request.user.id}_cache_version", 1, timeout=86400 * 30)

                # ⚡ Real-Time WebSocket Broadcast
                _eid = str(uuid.uuid4())
                channel_layer = get_channel_layer()
                async_to_sync(channel_layer.group_send)(
                    f"user_{response.user.id}_fulfillment",
                    {
                        "type": "fulfillment_update",
                        "event_id": _eid,
                        "seq": response.response_version,
                        "action": "status_change",
                        "data": {
                            "response_id": response.id,
                            "user_status": response.user_status,
                            "is_processing_started": response.is_processing_started,
                            "is_packed": response.is_packed,
                            "is_locked": response.is_locked,
                        }
                    }
                )
                try:
                    from .models import WSEventLog
                    WSEventLog.objects.create(
                        event_id=_eid, event_type='progress_update',
                        user_id=response.user.id, response_id=response.id,
                        payload={"action": action, "user_status": response.user_status, "seq": response.response_version}
                    )
                except Exception:
                    pass

                # 🔔 Notify user on locked/completed
                if action in ('mark_locked', 'mark_completed') and response.user.expo_push_token:
                    from .tasks import send_push_task
                    
                    if action == 'mark_locked':
                        if response.delivery_option == 'online':
                            title = "🚚 Out for Delivery"
                            body = f"Your order from {response.store_name} is out for delivery!"
                        else:
                            title = "🚀 Order Ready!"
                            body = f"Your medicine is ready at {response.store_name}!"
                    else: # mark_completed
                        title = "✅ Order Completed"
                        body = f"Your order from {response.store_name} is complete."

                    send_push_task.delay(
                        response.user.expo_push_token, title=title, body=body,
                        data={"response_id": response_id, "type": action.upper()}
                    )

                return Response({
                    "message": f"Action '{action}' applied successfully.",
                    "user_status": response.user_status,
                    "is_processing_started": response.is_processing_started,
                    "is_packed": response.is_packed,
                    "is_locked": response.is_locked,
                }, status=200)

        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Response not found."}, status=404)


class StoreSubmittedResponsesView(APIView):
    authentication_classes = [StoreTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        store = request.user

        if not store.is_active:
            return Response({"error": "Store is not verified or not active."}, status=403)
# if not store.is_verified or not store.is_active:
#             return Response({"error": "Store is not verified or not active."}, status=403)

        start_date_str = request.query_params.get("start_date")
        end_date_str = request.query_params.get("end_date")

        # 🚀 Production Optimization: Queryset Optimization (O(1))
        # Prefetch medicines and prescriptions to avoid N+1
        from django.db.models import Prefetch, Subquery, OuterRef
        
        # Prefetch medicines for each response
        medicines_prefetch = Prefetch('medicines', queryset=PrescriptionResponseMedicine.objects.all())
        
        # Find the latest store note ID per response to prefetch only that
        latest_note_qs = StoreReportNote.objects.filter(response=OuterRef('pk')).order_by('-created_at').values('id')[:1]

        from django.db.models import Prefetch, Subquery, OuterRef, Case, When, Value, IntegerField

        responses = PrescriptionResponse.objects.filter(store=store).select_related(
            'prescription', 'prescription__user', 'store'
        ).prefetch_related(
            medicines_prefetch
        ).annotate(
            latest_note_id=Subquery(latest_note_qs),
            is_emergency=Case(
                When(prescription__status='emergency', then=Value(0)),
                default=Value(1),
                output_field=IntegerField()
            )
        ).order_by('is_emergency', '-created_at')

        # Prefetch latest notes
        note_ids = [r.latest_note_id for r in responses if r.latest_note_id]
        notes_map = {n.id: n.note for n in StoreReportNote.objects.filter(id__in=note_ids)}
        
        # Attach to instances
        for r in responses:
            r.prefetched_store_note = notes_map.get(r.latest_note_id)

        # Filter by start_date and end_date if provided
        if start_date_str:
            try:
                start_date = make_aware(datetime.strptime(start_date_str, "%Y-%m-%d"))
                responses = responses.filter(created_at__gte=start_date)
            except ValueError:
                return Response({"error": "Invalid start_date format. Use YYYY-MM-DD."}, status=400)

        if end_date_str:
            try:
                end_date = make_aware(datetime.strptime(end_date_str, "%Y-%m-%d") + timedelta(days=1))
                responses = responses.filter(created_at__lt=end_date)
            except ValueError:
                return Response({"error": "Invalid end_date format. Use YYYY-MM-DD."}, status=400)

        responses = responses.order_by("-created_at")

        # ✅ Use your custom pagination class here
        paginator = CustomPagination()
        result_page = paginator.paginate_queryset(responses, request)

        # 💬 Resolve Chat Threads
        chat_threads = ChatThread.objects.filter(
            store=store,
            prescription_id__in=[r.prescription_id for r in result_page],
            user_id__in=[r.user_id for r in result_page]
        )
        chat_map = {(t.user_id, t.prescription_id): t.id for t in chat_threads}
        for r in result_page:
            r.chat_thread_id = chat_map.get((r.user_id, r.prescription_id))

        serializer = PrescriptionResponseSerializer(result_page, many=True)

        return paginator.get_paginated_response(serializer.data)

class StoreSubmittedResponseDetailView(RetrieveAPIView):
    authentication_classes = [StoreTokenAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = PrescriptionResponseSerializer

    def get(self, request, *args, **kwargs):
        store = request.user
        response_id = kwargs.get("id")

        try:
            response = PrescriptionResponse.objects.get(id=response_id, store=store)
        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Response not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = self.serializer_class(response)
        return Response(serializer.data, status=status.HTTP_200_OK)
# class GetResponsesForUserPrescription(APIView):
#     authentication_classes = [UserTokenAuthentication]  # Assuming User is authenticated via Token
#     permission_classes = [IsAuthenticated]
#     # 👇 REMOVE this line if you don’t want pagination at all
#     # pagination_class = CustomPagination

#     def get(self, request, *args, **kwargs):
#         user_id = kwargs.get('user_id')
#         user = request.user  # The currently authenticated user

#         if user.id != int(user_id):
#             return Response({"error": "You are not authorized to view this user's responses."}, status=403)

#         try:
#             target_user = User.objects.get(id=user_id)
#         except User.DoesNotExist:
#             return Response({"error": "Target user not found."}, status=404)

#         # Get all responses for prescriptions belonging to the target user
#         responses = PrescriptionResponse.objects.filter(prescription__user=target_user)

#         # Searching: Filter responses by response_text or store_name
#         search_query = request.query_params.get('search', None)
#         if search_query:
#             responses = responses.filter(
#                 Q(response_text__icontains=search_query) |
#                 Q(store_name__icontains=search_query)
#             )

#         # Sorting: Sort by created_at or any other field
#         sort_by = request.query_params.get('sort_by', 'created_at')  # Default sorting by created_at
#         responses = responses.order_by(f'-{sort_by}')  # Always newest first

#         # 👇 No pagination — serialize everything
#         response_data = PrescriptionResponseSerializer(responses, many=True).data

#         return Response({
#             "count": len(response_data),
#             "results": response_data
#         })
# class GetResponsesForUserPrescription(APIView):
#     authentication_classes = [UserTokenAuthentication]
#     permission_classes = [IsAuthenticated]

#     def get(self, request, *args, **kwargs):
#         user_id = kwargs.get('user_id')
#         user = request.user  # The currently authenticated user

#         if user.id != int(user_id):
#             return Response({"error": "You are not authorized to view this user's responses."}, status=403)

#         try:
#             target_user = User.objects.get(id=user_id)
#         except User.DoesNotExist:
#             return Response({"error": "Target user not found."}, status=404)

#         # Base queryset
#         responses = PrescriptionResponse.objects.filter(prescription__user=target_user)

#         # ✅ Filter by date range (created_at)
#         start_date_str = request.query_params.get("start_date")
#         end_date_str = request.query_params.get("end_date")

#         if start_date_str and end_date_str:
#             try:
#                 start_date = parse_date(start_date_str)
#                 end_date = parse_date(end_date_str)
#                 if start_date and end_date:
#                     start_datetime = make_aware(datetime.combine(start_date, datetime.min.time()))
#                     end_datetime = make_aware(datetime.combine(end_date + timedelta(days=1), datetime.min.time()))
#                     responses = responses.filter(created_at__range=(start_datetime, end_datetime))
#             except Exception as e:
#                 return Response({"error": f"Date filter error: {str(e)}"}, status=400)

#         # 🔍 Search filter
#         search_query = request.query_params.get('search', None)
#         if search_query:
#             responses = responses.filter(
#                 Q(response_text__icontains=search_query) |
#                 Q(store_name__icontains=search_query)
#             )

#         # ⬇️ Sort
#         sort_by = request.query_params.get('sort_by', 'created_at')
#         responses = responses.order_by(f'-{sort_by}')

#         # 🔢 Serialize
#         response_data = PrescriptionResponseSerializer(responses, many=True).data

#         return Response({
#             "count": len(response_data),
#             "results": response_data
#         })

# class GetResponsesForUserPrescription(APIView):
#     authentication_classes = [UserTokenAuthentication]
#     permission_classes = [IsAuthenticated]

#     def get(self, request, *args, **kwargs):
#         user_id = kwargs.get('user_id')
#         user = request.user

#         if user.id != int(user_id):
#             return Response({"error": "You are not authorized to view this user's responses."}, status=403)

#         try:
#             target_user = User.objects.get(id=user_id)
#         except User.DoesNotExist:
#             return Response({"error": "Target user not found."}, status=404)

#         # Base queryset
#         responses = PrescriptionResponse.objects.filter(prescription__user=target_user)

#         # Filter by date
#         start_date_str = request.query_params.get("start_date")
#         end_date_str = request.query_params.get("end_date")


#         if start_date_str and end_date_str:
#             try:
#                 start_date = parse_date(start_date_str)
#                 end_date = parse_date(end_date_str)
#                 if start_date and end_date:
#                     start_datetime = make_aware(datetime.combine(start_date, datetime.min.time()))
#                     end_datetime = make_aware(datetime.combine(end_date + timedelta(days=1), datetime.min.time()))
#                     responses = responses.filter(created_at__range=(start_datetime, end_datetime))
#             except Exception as e:
#                 return Response({"error": f"Date filter error: {str(e)}"}, status=400)

#         # Search
#         search_query = request.query_params.get('search')
#         if search_query:
#             responses = responses.filter(
#                 Q(response_text__icontains=search_query) |
#                 Q(store_name__icontains=search_query)
#             )

#         # Sorting
#         sort_by = request.query_params.get('sort_by', 'created_at')
#         responses = responses.order_by(f'-{sort_by}')

#         # Apply pagination
#         paginator = CustomPagination()
#         paginated_responses = paginator.paginate_queryset(responses, request)
#         serialized_data = PrescriptionResponseSerializer(paginated_responses, many=True).data

#         return paginator.get_paginated_response(serialized_data)
class GetResponsesForUserPrescription(APIView):
    authentication_classes = [UserTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        user_id = kwargs.get('user_id')
        user = request.user

        if user.id != int(user_id):
            return Response({"error": "You are not authorized to view this user's responses."}, status=403)

        try:
            target_user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            return Response({"error": "Target user not found."}, status=404)

        # Base queryset
        responses = PrescriptionResponse.objects.filter(prescription__user=target_user)

        # ✅ Filter by date (default to current date)
        start_date_str = request.query_params.get("start_date")
        end_date_str = request.query_params.get("end_date")

        try:
            if start_date_str and end_date_str:
                start_date = parse_date(start_date_str)
                end_date = parse_date(end_date_str)
            else:
                today = timezone.now().date()
                start_date = end_date = today

            start_datetime = make_aware(datetime.combine(start_date, datetime.min.time()))
            end_datetime = make_aware(datetime.combine(end_date + timedelta(days=1), datetime.min.time()))
            responses = responses.filter(created_at__range=(start_datetime, end_datetime))
        except Exception as e:
            return Response({"error": f"Date filter error: {str(e)}"}, status=400)

        # 🔍 Search
        search_query = request.query_params.get('search')
        if search_query:
            responses = responses.filter(
                Q(response_text__icontains=search_query) |
                Q(store_name__icontains=search_query)
            )

        # ⏱️ Sorting
        sort_by = request.query_params.get('sort_by', 'created_at')
        responses = responses.order_by(f'-{sort_by}')

        # 📄 Pagination
        paginator = CustomPagination()
        paginated_responses = paginator.paginate_queryset(responses, request)

        # 💬 Resolve Chat Threads
        chat_threads = ChatThread.objects.filter(
            user=user,
            prescription_id__in=[r.prescription_id for r in paginated_responses],
            store_id__in=[r.store_id for r in paginated_responses]
        )
        chat_map = {(t.store_id, t.prescription_id): t.id for t in chat_threads}
        
        # 🏆 Ranking & Score Injection v4
        from .utils.ranking import calculate_quality_score, get_smart_tags
        from django.db.models import Max, Min
        
        try:
            # 1. Get Price Thresholds for the batch
            agg = responses.aggregate(overall_max=Max('total_amount'), overall_min=Min('total_amount'))
            price_thresholds = {'max': agg['overall_max'], 'min': agg['overall_min']}
            
            # 2. Calculate scores for all responses in the batch
            for r in responses:
                if r.store:
                    r.quality_score = calculate_quality_score(r.store, r, price_thresholds)
                else:
                    r.quality_score = Decimal('0.0')
                
                r.chat_thread_id = chat_map.get((r.store_id, r.prescription_id))
                r.smart_tags = get_smart_tags(r, responses)
                
            # 3. Identify Unique Best Value Winner
            best_value_candidate = None
            max_bv_score = Decimal('-1.0')
            
            for r in responses:
                avail_val = {'exact_brand': 100, 'all_generic': 90, 'mixed': 70}.get((r.quotation_scenario or '').lower(), 40)
                if avail_val >= 80: # Criteria: High availability
                    if r.quality_score > max_bv_score:
                        max_bv_score = r.quality_score
                        best_value_candidate = r
            
            if best_value_candidate:
                if "Best Value" not in best_value_candidate.smart_tags:
                    best_value_candidate.smart_tags.insert(0, "Best Value")
            
            # 4. Batch Update to DB
            for r in responses:
                PrescriptionResponse.objects.filter(id=r.id).update(quality_score=r.quality_score)
                if r.store_id:
                    Store.objects.filter(id=r.store_id).update(
                        quality_score=r.quality_score,
                        exposure_count=F('exposure_count') + 1
                    )
            
            # Sort by Quality Score (Primary Rank)
            responses = sorted(responses, key=lambda x: x.quality_score, reverse=True)

        except Exception as e:
            logger.error(f"RANKING ENGINE FAILURE: {str(e)}")
            # 🛡️ EMERGENCY FALLBACK SORTING (Availability -> Price -> Rating)
            # This ensures the app NEVER crashes even if logic fails
            responses = responses.order_by('quotation_scenario', 'total_amount', '-store__average_rating')
            logger.warning("Using Emergency Fallback Sort (Availability > Price > Rating)")

        serialized_data = PrescriptionResponseSerializer(paginated_responses, many=True).data

        return paginator.get_paginated_response(serialized_data)
class UpdateResponseStatusAPIView(APIView):
    authentication_classes = [UserTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def patch(self, request, response_id):
        status = request.data.get("user_status")
        delivery_option = request.data.get("delivery_option")
        cancel_reason = request.data.get("cancel_reason")

        try:
            from django.core.exceptions import ValidationError
            with transaction.atomic():
                # 🔒 Atomic Lock: Pessimistic locking for state transition
                response_obj = PrescriptionResponse.objects.select_for_update().get(id=response_id, user=request.user)
                
                if status:
                    response_obj.user_status = status
                    if status == 'cancelled':
                        response_obj.cancel_reason = cancel_reason
                        response_obj.cancelled_by = 'user'
                    
                    if status == 'accepted':
                        from .tasks import notify_store_order_accepted_task
                        notify_store_order_accepted_task.delay(response_id, 'ACCEPTED')

                if delivery_option:
                    response_obj.delivery_option = delivery_option
                    from .tasks import notify_store_order_accepted_task
                    notify_store_order_accepted_task.delay(response_id, 'DELIVERY_SELECTED')

                response_obj.save(user_context=request.user) # 🛡️ FSM validation
                
                # 💥 INVALIDATE Store Cache to prevent UI desyncs
                if response_obj.store:
                    from django.core.cache import cache
                    try:
                        cache.incr(f"store_{response_obj.store.id}_cache_version")
                    except ValueError:
                        cache.set(f"store_{response_obj.store.id}_cache_version", 1, timeout=86400 * 30)

                # 🚀 Real-time WebSocket Broadcast
                self._broadcast_status_change(response_obj)

            return Response({
                "message": "Update successful.",
                "response": PrescriptionResponseSerializer(response_obj).data
            }, status=200)

        except ValidationError as e:
            return Response({"error": str(e.message if hasattr(e, 'message') else e)}, status=400)
        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Response not found or not authorized."}, status=404)
        except Exception as e:
            return Response({"error": f"Unexpected error: {str(e)}"}, status=500)

    def _broadcast_status_change(self, response_obj):
        """Helper to send WebSocket updates to the store."""
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync
        import uuid
        
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f"store_{response_obj.store.id}_fulfillment",
            {
                "type": "fulfillment_update",
                "event_id": str(uuid.uuid4()),
                "seq": response_obj.response_version,
                "action": "status_change",
                "data": {
                    "id": response_obj.id,
                    "prescription_id": response_obj.prescription.id,
                    "user_status": response_obj.user_status,
                    "delivery_option": response_obj.delivery_option,
                    "cancelled_by": response_obj.cancelled_by,
                    "cancel_reason": response_obj.cancel_reason,
                    "is_locked": response_obj.is_locked,
                    "updated_at": response_obj.updated_at.isoformat()
                }
            }
        )
    def delete(self, request, response_id):
        try:
            response = PrescriptionResponse.objects.get(id=response_id, user=request.user)
            if response.is_locked:
                return Response({"error": "LOCKED order cannot be deleted."}, status=403)
            response.delete()
            return Response({"message": "Response deleted successfully."}, status=200)
        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Response not found"}, status=404)

class UserContactNoteUpdateView(APIView):
    authentication_classes = [UserTokenAuthentication]
    permission_classes = [IsAuthenticated]
    # def post(self, request, response_id):
    #     try:
    #         response = PrescriptionResponse.objects.get(id=response_id, user=request.user)
    #     except PrescriptionResponse.DoesNotExist:
    #         return Response({"error": "Response not found"}, status=404)

    #     note = request.data.get("note")
    #     if not note:
    #         return Response({"error": "Note is required"}, status=400)

    #     response.user_contact_note = note
    #     response.save()
    #     return Response({"success": True, "message": "Note saved successfully"}, status=200)
    def post(self, request, response_id):
        try:
            response = PrescriptionResponse.objects.get(id=response_id, user=request.user)
        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Response not found"}, status=404)

        note = request.data.get("note")
        if not note:
            return Response({"error": "Note is required"}, status=400)
            
        response.user_contact_note = note
        response.save()
        # ✅ Save to ReportNote table
        ReportNote.objects.create(
            response=response,
            user=request.user,
            note=note
        )

        # Notify store about user note (async via Celery)
        if response.store and response.store.expo_push_token:
            try:
                from .tasks import send_push_task
                send_push_task.delay(
                    response.store.expo_push_token,
                    "New message from User",
                    f"User sent a note for prescription #{response.prescription.id}",
                    {"prescription_id": response.prescription.id, "type": "USER_NOTE"}
                )
            except Exception as e:
                logger.warning(f"Could not queue user note notification: {e}")

        return Response({"success": True, "message": "Note saved successfully"}, status=200)

    def get(self, request, response_id):
        try:
            response = PrescriptionResponse.objects.get(id=response_id)
        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Response not found"}, status=404)

        reports = ReportNote.objects.filter(response=response, user=request.user).order_by('-created_at')
        report_data = [
            {
                "note": report.note,
                "created_at": report.created_at.strftime('%Y-%m-%d %H:%M:%S')
            }
            for report in reports
        ]

        return Response({
            "count": reports.count(),
            "reports": report_data
        }, status=200)
        
# class StoreContactNoteUpdateView(APIView):
#     authentication_classes = [StoreTokenAuthentication]
#     permission_classes = [IsAuthenticated]

#     def post(self, request, response_id):
#         try:
#             response = PrescriptionResponse.objects.get(id=response_id, store=request.user)
#         except PrescriptionResponse.DoesNotExist:
#             return Response({"error": "Response not found or unauthorized"}, status=404)

#         note = request.data.get("note")
#         if not note:
#             return Response({"error": "Note is required"}, status=400)

#         response.store_contact_note = note
#         response.save()

#         StoreReportNote.objects.create(
#             response=response,
#             store=request.user,
#             note=note
#         )

#         return Response({"success": True, "message": "Store note saved successfully"}, status=200)

#     def get(self, request, response_id):
#         try:
#             response = PrescriptionResponse.objects.get(id=response_id)
#         except PrescriptionResponse.DoesNotExist:
#             return Response({"error": "Response not found"}, status=404)

#         reports = StoreReportNote.objects.filter(response=response, store=request.user).order_by('-created_at')
#         report_data = [
#             {
#                 "note": report.note,
#                 "created_at": report.created_at.strftime('%Y-%m-%d %H:%M:%S')
#             }
#             for report in reports
#         ]

#         return Response({
#             "count": reports.count(),
#             "reports": report_data
#         }, status=200)
# class StoreContactNoteView(APIView):
#     authentication_classes = [StoreTokenAuthentication]
#     permission_classes = [IsAuthenticated]

#     def post(self, request, response_id):
#         note = request.data.get('note')
#         if not note:
#             return Response({"error": "Note is required"}, status=400)

#         try:
#             response = PrescriptionResponse.objects.get(id=response_id)
#         except PrescriptionResponse.DoesNotExist:
#             return Response({"error": "PrescriptionResponse not found"}, status=404)

#         try:
#             StoreReportNote.objects.create(
#                 response=response,
#                 store=request.user,  # request.user is store because of StoreTokenAuthentication
#                 note=note
#             )
#             return Response({"message": "Store note saved successfully"}, status=201)
#         except Exception as e:
#             return Response({"error": str(e)}, status=500)
# class StoreContactNoteView(APIView):
#     authentication_classes = [StoreTokenAuthentication]
#     permission_classes = [IsAuthenticated]

#     def post(self, request, response_id):
#         try:
#             response = PrescriptionResponse.objects.get(id=response_id, store=request.user)
#         except PrescriptionResponse.DoesNotExist:
#             return Response({"error": "Response not found"}, status=404)

#         note = request.data.get('note')
#         if not note:
#             return Response({"error": "Note is required"}, status=400)

#         try:
#             StoreReportNote.objects.create(
#                 response=response,
#                 store=request.user,
#                 note=note
#             )
#             return Response({"message": "Store note saved successfully"}, status=201)
#         except Exception as e:
#             return Response({"error": str(e)}, status=500)
class StoreContactNoteView(APIView):
    authentication_classes = [StoreTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, response_id):
        try:
            # 🛡️ Layer 3 Protection: View Level Guard
            # using select_for_update to avoid races
            with transaction.atomic():
                response = PrescriptionResponse.objects.select_for_update().get(prescription_id=response_id, store=request.user)
                
                if response.is_locked:
                    return Response({"error": "LOCKED order cannot be modified."}, status=403)

                note = request.data.get('note')
                if not note:
                    return Response({"error": "Note is required"}, status=400)

                StoreReportNote.objects.create(
                    response=response,
                    store=request.user,
                    note=note
                )
                
                # ✅ Reset accountability flag if they were marked unresponsive
                response.is_unresponsive = False
                response.save()
            
            # Notify user about store note (async via Celery)
            target_user = response.prescription.user
            if target_user and target_user.expo_push_token:
                try:
                    from .tasks import send_push_task
                    send_push_task.delay(
                        target_user.expo_push_token,
                        f"Message from {request.user.name}",
                        f"The pharmacy has sent you a note: {note[:60]}...",
                        {"prescription_id": response.prescription.id, "type": "STORE_NOTE"}
                    )
                except Exception as e:
                    logger.warning(f"Could not queue store note notification: {e}")

            return Response({"message": "Store note saved successfully"}, status=201)
        except Exception as e:
            return Response({"error": str(e)}, status=500)
    def get(self, request, response_id):
        try:
            response = PrescriptionResponse.objects.get(prescription_id=response_id, store=request.user)
        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Response not found"}, status=404)

        # 👇 Get all notes by store on that response
        notes = StoreReportNote.objects.filter(response=response, store=request.user).order_by('-created_at')

        report_data = [
            {
                "note": note.note,
                "created_at": note.created_at.strftime('%Y-%m-%d %H:%M:%S')
            }
            for note in notes
        ]

        return Response({
            "count": notes.count(),
            "reports": report_data
        }, status=200)

class GetResponseByIdViewForUserPrescription(APIView):
    authentication_classes = [UserTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, response_id):
        try:
            response = PrescriptionResponse.objects.get(id=response_id)
        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Response not found."}, status=404)

        # Ensure only the user who owns the prescription can see this response
        if request.user != response.prescription.user:
            return Response({"error": "You are not authorized to view this response."}, status=403)

        serializer = PrescriptionResponseSerializer(response)
        return Response(serializer.data)
class DeletePrescriptionResponse(APIView):
    authentication_classes = [StoreTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def delete(self, request, *args, **kwargs):
        response_id = kwargs.get('response_id')
        user = request.user

        # Find the response to delete
        try:
            response = PrescriptionResponse.objects.get(id=response_id, user=user)
        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Response not found or you are not authorized to delete this response."}, status=404)

        # Delete the response
        response.delete()

        return Response({"message": "Response deleted successfully."}, status=204)





# class PublicPrescriptionListView(APIView):
#     authentication_classes = [UserTokenAuthentication]
#     permission_classes = [IsAuthenticated]
#     def get(self, request, *args, **kwargs):
#         user_id = request.query_params.get('user_id')
#         start_date = request.query_params.get('start_date')
#         end_date = request.query_params.get('end_date')

#         prescriptions = Prescription.objects.all()

#         if user_id:
#             try:
#                 user = User.objects.get(id=user_id)
#                 prescriptions = prescriptions.filter(user=user)
#             except User.DoesNotExist:
#                 raise NotFound({'error': 'User not found'})

#         if start_date and end_date:
#             start = datetime.strptime(start_date, "%Y-%m-%d")
#             end = datetime.strptime(end_date, "%Y-%m-%d")
#             prescriptions = prescriptions.filter(uploaded_at__date__range=(start, end))

#         prescriptions = prescriptions.order_by('-uploaded_at')

#         # Apply pagination
#         paginator = CustomPagination()
#         result_page = paginator.paginate_queryset(prescriptions, request)
#         serializer = PrescriptionSerializer(result_page, many=True)
#         return paginator.get_paginated_response(serializer.data)
# class PublicPrescriptionListView(APIView):
#     authentication_classes = [UserTokenAuthentication]
#     permission_classes = [IsAuthenticated]

#     def get(self, request, *args, **kwargs):
#         user_id = request.query_params.get('user_id')
#         start_date = request.query_params.get('start_date')
#         end_date = request.query_params.get('end_date')

#         prescriptions = Prescription.objects.all()

#         # Filter by user
#         if user_id:
#             try:
#                 user = User.objects.get(id=user_id)
#                 prescriptions = prescriptions.filter(user=user)
#             except User.DoesNotExist:
#                 raise NotFound({'error': 'User not found'})

#         # Filter by full date range (timezone-aware)
#         if start_date and end_date:
#             try:
#                 start = datetime.strptime(start_date, "%Y-%m-%d")
#                 end = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)

#                 # Make timezone-aware only if needed
#                 try:
#                     if is_naive(start):
#                         start = make_aware(start)
#                     if is_naive(end):
#                         end = make_aware(end)
#                 except Exception as e:
#                     print("Timezone error:", e)

#                 prescriptions = prescriptions.filter(uploaded_at__range=(start, end))
#             except ValueError:
#                 return Response({'error': 'Invalid date format. Use YYYY-MM-DD'}, status=400)

#         prescriptions = prescriptions.order_by('-uploaded_at')

#         paginator = CustomPagination()
#         result_page = paginator.paginate_queryset(prescriptions, request)
#         serializer = PrescriptionSerializer(result_page, many=True)
#         return paginator.get_paginated_response(serializer.data)
class PublicPrescriptionListView(APIView):
    authentication_classes = [UserTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        user_id = request.query_params.get('user_id')
        start_date_str = request.query_params.get('start_date')
        end_date_str = request.query_params.get('end_date')

        prescriptions = Prescription.objects.all().prefetch_related('target_stores__store')

        if user_id:
            try:
                user = User.objects.get(id=user_id)
                prescriptions = prescriptions.filter(user=user)
            except User.DoesNotExist:
                raise NotFound({'error': 'User not found'})

        if start_date_str and end_date_str:
            start = parse_datetime(start_date_str)
            end = parse_datetime(end_date_str)

            if not start or not end:
                return Response({'error': 'Invalid datetime format.'}, status=400)

            # If both datetime are the same day, expand to full day
            if start.date() == end.date():
                start = datetime.combine(start.date(), datetime.min.time())
                end = datetime.combine(start.date() + timedelta(days=1), datetime.min.time())

            # Make timezone aware
            if is_naive(start):
                start = make_aware(start)
            if is_naive(end):
                end = make_aware(end)

            prescriptions = prescriptions.filter(uploaded_at__range=(start, end))

        prescriptions = prescriptions.order_by('-uploaded_at')

        paginator = CustomPagination()
        result_page = paginator.paginate_queryset(prescriptions, request)
        serializer = PrescriptionSerializer(result_page, many=True)
        return paginator.get_paginated_response(serializer.data)
class UserAuthentication(BaseAuthentication):
    permission_classes = [AllowAny]  # Allow unauthenticated users to access login

    def authenticate(self, request):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return None
        try:
            token = auth_header.split(' ')[1]
            user = User.objects.get(token=token)
            return (user, None)
        except (IndexError, User.DoesNotExist):
            return None

class UserRegisterView(APIView):
    permission_classes = [AllowAny]  # Allow unauthenticated users to access login

    def post(self, request):
        serializer = UserSerializer(data=request.data)
        if serializer.is_valid():
            User.objects.create(
                name=serializer.validated_data['name'],
                mobile=serializer.validated_data['mobile'],
                email=serializer.validated_data['email'],
                address=serializer.validated_data['address'],
                pincode=serializer.validated_data['pincode'],
                password=request.data['password']
            )
            return Response({"msg": "User registered successfully!"}, status=201)
        return Response(serializer.errors, status=400)

class UserLoginView(APIView):
    permission_classes = [AllowAny]  # Allow unauthenticated users to access login

    def post(self, request):
        serializer = UserLoginSerializer(data=request.data)
        if serializer.is_valid():
            try:
                user = User.objects.get(email=serializer.validated_data['email'])
                if user.check_password(serializer.validated_data['password']):
                    if not user.token:
                        user.token = str(uuid.uuid4())
                        user.save()
                    return Response({
                        "msg": "Login successful",
                        "user_id": user.id,
                        "token": user.token,
                        "user_type": "user"

                    })
                else:
                    return Response({"error": "Invalid credentials"}, status=401)
            except User.DoesNotExist:
                return Response({"error": "User not found"}, status=404)
        return Response(serializer.errors, status=400)

class UserLogoutView(APIView):
    # permission_classes = [AllowAny]  # Allow unauthenticated users to access login

    authentication_classes = [UserTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        user.token = None
        user.save()
        return Response({"msg": "Logout successful"}, status=200)

class LoggedInUserView(APIView):
    authentication_classes = [UserTokenAuthentication]

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        serializer = UserSerializer(user)
        return Response(serializer.data)
    def patch(self, request):
        user = request.user
        serializer = UserSerializer(user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
class LoggedInStoreView(APIView):
    authentication_classes = [StoreTokenAuthentication]

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        serializer = UserSerializer(user)
        return Response(serializer.data)

# class NearbyPrescriptionsView(APIView):
#     authentication_classes = [StoreTokenAuthentication]
#     permission_classes = [IsAuthenticated]

#     def get(self, request, *args, **kwargs):
#         store = request.user

#         if not store.is_verified or not store.is_active:
#             return Response({"error": "Store is not verified or not active."}, status=403)

#         if not store.latitude or not store.longitude:
#             return Response({"error": "Store latitude and longitude are not available."}, status=400)

#         store_lat = store.latitude
#         store_lon = store.longitude

#         prescriptions = Prescription.objects.all()

#         nearby_prescriptions = []
#         for prescription in prescriptions:
#             if prescription.latitude and prescription.longitude:
#                 distance = calculate_distance(store_lat, store_lon, prescription.latitude, prescription.longitude)
#                 if distance <= 10:
#                     prescription.distance = distance  # 👈 attach distance
#                     prescription.store_lat = store_lat
#                     prescription.store_lon = store_lon
#                     prescription.store_address = store.address
#                     nearby_prescriptions.append(prescription)

#         serializer = PrescriptionSerializer(nearby_prescriptions, many=True)
#         return Response(serializer.data, status=200)

# class NearbyPrescriptionsView(APIView):
#     authentication_classes = [StoreTokenAuthentication]
#     permission_classes = [IsAuthenticated]
#     pagination_class = CustomPagination  # Use your custom pagination

#     def get(self, request, *args, **kwargs):
#         store = request.user

#         if not store.is_verified or not store.is_active:
#             return Response({"error": "Store is not verified or not active."}, status=403)

#         if not store.latitude or not store.longitude:
#             return Response({"error": "Store latitude and longitude are not available."}, status=400)

#         store_lat = store.latitude
#         store_lon = store.longitude

#         prescriptions = Prescription.objects.all()

#         # Filter by search query if provided (adjust fields accordingly)
#         search_query = request.query_params.get('search', None)
#         if search_query:
#             prescriptions = prescriptions.filter(
#                 Q(description__icontains=search_query) |  # example field, change as per your model
#                 Q(user__username__icontains=search_query)  # example related user field
#             )

#         # Calculate distances and filter prescriptions within 10 km
#         nearby_prescriptions = []
#         for prescription in prescriptions:
#             if prescription.latitude and prescription.longitude:
#                 distance = calculate_distance(store_lat, store_lon, prescription.latitude, prescription.longitude)
#                 if distance <= 10:
#                     prescription.distance = distance
#                     prescription.store_lat = store_lat
#                     prescription.store_lon = store_lon
#                     prescription.store_address = store.address
#                     nearby_prescriptions.append(prescription)

#         # Sort by distance ascending
#         nearby_prescriptions.sort(key=lambda x: x.distance)

#         # Pagination
#         paginator = self.pagination_class()
#         page = paginator.paginate_queryset(nearby_prescriptions, request)
#         serializer = PrescriptionSerializer(page, many=True)

#         return paginator.get_paginated_response(serializer.data)

# class NearbyPrescriptionsView(APIView):
#     authentication_classes = [StoreTokenAuthentication]
#     permission_classes = [IsAuthenticated]
#     pagination_class = CustomPagination

#     def get(self, request, *args, **kwargs):
#         store = request.user

#         if not store.is_verified or not store.is_active:
#             return Response({"error": "Store is not verified or not active."}, status=403)

#         if not store.latitude or not store.longitude:
#             return Response({"error": "Store latitude and longitude are not available."}, status=400)

#         store_lat = store.latitude
#         store_lon = store.longitude

#         # prescriptions = Prescription.objects.all()
#         prescriptions = Prescription.objects.all().order_by('-uploaded_at')


#         # 🔍 Search filter
#         search_query = request.query_params.get('search')
#         if search_query:
#             prescriptions = prescriptions.filter(
#                 Q(description__icontains=search_query) |
#                 Q(user__username__icontains=search_query)
#             )

#         # 📅 Date filter
#         start_date = request.query_params.get('start_date')
#         end_date = request.query_params.get('end_date')

#         if start_date and end_date:
#             try:
#                 start = datetime.strptime(start_date, "%Y-%m-%d")
#                 end = datetime.strptime(end_date, "%Y-%m-%d")
#                 prescriptions = prescriptions.filter(uploaded_at__date__range=(start, end))
#             except ValueError:
#                 return Response({"error": "Invalid date format. Use YYYY-MM-DD."}, status=400)

#         # 📍 Distance filter (within 10 km)
#         nearby_prescriptions = []
#         for prescription in prescriptions:
#             if prescription.latitude and prescription.longitude:
#                 distance = calculate_distance(store_lat, store_lon, prescription.latitude, prescription.longitude)
#                 if distance <= 10:
#                     prescription.distance = distance
#                     prescription.store_lat = store_lat
#                     prescription.store_lon = store_lon
#                     prescription.store_address = store.address
#                     nearby_prescriptions.append(prescription)

#         # 🧭 Sort by distance
#         nearby_prescriptions.sort(key=lambda x: x.distance)

#         # 📄 Pagination
#         paginator = self.pagination_class()
#         page = paginator.paginate_queryset(nearby_prescriptions, request)
#         serializer = PrescriptionSerializer(page, many=True)

#         return paginator.get_paginated_response(serializer.data)
# class NearbyPrescriptionsView(APIView):
#     authentication_classes = [StoreTokenAuthentication]
#     permission_classes = [IsAuthenticated]
#     pagination_class = CustomPagination

#     def get(self, request, *args, **kwargs):
#         store = request.user

#         if not store.is_verified or not store.is_active:
#             return Response({"error": "Store is not verified or not active."}, status=403)

#         if not store.latitude or not store.longitude:
#             return Response({"error": "Store latitude and longitude are not available."}, status=400)

#         store_lat = store.latitude
#         store_lon = store.longitude

#         # Start with all prescriptions sorted by latest first
#         prescriptions = Prescription.objects.all().order_by('-uploaded_at')

#         # 🔍 Search filter
#         search_query = request.query_params.get('search')
#         if search_query:
#             prescriptions = prescriptions.filter(
#                 Q(description__icontains=search_query) |
#                 Q(user__username__icontains=search_query)
#             )

#         # 📅 Date filter
#         start_date = request.query_params.get('start_date')
#         end_date = request.query_params.get('end_date')

#         if start_date and end_date:
#             try:
#                 start = datetime.strptime(start_date, "%Y-%m-%d")
#                 end = datetime.strptime(end_date, "%Y-%m-%d")
#                 prescriptions = prescriptions.filter(uploaded_at__date__range=(start, end))
#             except ValueError:
#                 return Response({"error": "Invalid date format. Use YYYY-MM-DD."}, status=400)

#         # 📍 Distance filter (within 10 km)
#         nearby_prescriptions = []
#         for prescription in prescriptions:
#             if prescription.latitude and prescription.longitude:
#                 distance = calculate_distance(store_lat, store_lon, prescription.latitude, prescription.longitude)
#                 if distance <= 10:
#                     prescription.distance = distance
#                     prescription.store_lat = store_lat
#                     prescription.store_lon = store_lon
#                     prescription.store_address = store.address
#                     nearby_prescriptions.append(prescription)

#         # ❌ REMOVE sort by distance to keep uploaded_at order
#         # nearby_prescriptions.sort(key=lambda x: x.distance)  <-- delete this line

#         # 📄 Pagination
#         paginator = self.pagination_class()
#         page = paginator.paginate_queryset(nearby_prescriptions, request)
#         serializer = PrescriptionSerializer(page, many=True)

#         return paginator.get_paginated_response(serializer.data)
# class NearbyPrescriptionsView(APIView):
#     authentication_classes = [StoreTokenAuthentication]
#     permission_classes = [IsAuthenticated]
#     pagination_class = CustomPagination

#     def get(self, request, *args, **kwargs):
#         store = request.user

#         if not store.is_verified or not store.is_active:
#             return Response({"error": "Store is not verified or not active."}, status=403)

#         if not store.latitude or not store.longitude:
#             return Response({"error": "Store latitude and longitude are not available."}, status=400)

#         store_lat = store.latitude
#         store_lon = store.longitude

#         # Start with all prescriptions sorted by latest first
#         prescriptions = Prescription.objects.all().order_by('-uploaded_at')

#         # 🔍 Search filter
#         search_query = request.query_params.get('search')
#         if search_query:
#             prescriptions = prescriptions.filter(
#                 Q(description__icontains=search_query) |
#                 Q(user__username__icontains=search_query)
#             )

#         # 📅 Date filter — default: today
#         start_date = request.query_params.get('start_date')
#         end_date = request.query_params.get('end_date')

#         if start_date and end_date:
#             try:
#                 start = datetime.strptime(start_date, "%Y-%m-%d")
#                 end = datetime.strptime(end_date, "%Y-%m-%d")
#                 prescriptions = prescriptions.filter(uploaded_at__date__range=(start, end))
#             except ValueError:
#                 return Response({"error": "Invalid date format. Use YYYY-MM-DD."}, status=400)
#         else:
#             today = timezone.now().date()
#             prescriptions = prescriptions.filter(uploaded_at__date=today)

#         # 📍 Distance filter (within 10 km)
#         nearby_prescriptions = []
#         for prescription in prescriptions:
#             if prescription.latitude and prescription.longitude:
#                 distance = calculate_distance(store_lat, store_lon, prescription.latitude, prescription.longitude)
#                 if distance <= 10:
#                     prescription.distance = distance
#                     prescription.store_lat = store_lat
#                     prescription.store_lon = store_lon
#                     prescription.store_address = store.address
#                     nearby_prescriptions.append(prescription)

#         # ❌ No distance sorting to preserve uploaded_at order

#         # 📄 Pagination
#         paginator = self.pagination_class()
#         page = paginator.paginate_queryset(nearby_prescriptions, request)
#         serializer = PrescriptionSerializer(page, many=True)

#         return paginator.get_paginated_response(serializer.data)
# class NearbyPrescriptionsView(APIView):
#     authentication_classes = [StoreTokenAuthentication]
#     permission_classes     = [IsAuthenticated]
#     pagination_class       = CustomPagination

#     def get(self, request, *args, **kwargs):
#         store = request.user

#         # ✅ Store status checks
#         # if not store.is_verified or not store.is_active:
#         #     return Response({"error": "Store is not verified or not active."}, status=403)

#         if not store.is_active:
#             return Response({"error": "Store is not active."}, status=403)

#         if not store.latitude or not store.longitude:
#             return Response({"error": "Store latitude and longitude are not available."}, status=400)

#         store_lat, store_lon = store.latitude, store.longitude

#         # 🔄 Base queryset (latest first)
#         prescriptions = Prescription.objects.all().order_by('-uploaded_at')

#         # 🔍 Search filter
#         search_query = request.query_params.get('search')
#         if search_query:
#             prescriptions = prescriptions.filter(
#                 Q(user__name__icontains=search_query) |
#                 Q(user_address__icontains=search_query)
#             )

#         # 📅 Date filter (default = today)
#         start_date = request.query_params.get('start_date')
#         end_date   = request.query_params.get('end_date')

#         if start_date and end_date:
#             try:
#                 start = datetime.strptime(start_date, "%Y-%m-%d")
#                 end   = datetime.strptime(end_date,   "%Y-%m-%d")
#                 prescriptions = prescriptions.filter(
#                     uploaded_at__date__range=(start, end)
#                 )
#             except ValueError:
#                 return Response(
#                     {"error": "Invalid date format. Use YYYY-MM-DD."},
#                     status=400
#                 )
#         else:
#             prescriptions = prescriptions.filter(uploaded_at__date=timezone.now().date())

#         # 📍 Distance filter (≤ 10 km)
#         nearby = []
#         for p in prescriptions:
#             if p.latitude and p.longitude:
#                 dist = calculate_distance(store_lat, store_lon, p.latitude, p.longitude)
#                 if dist <= 10:
#                     # attach extra attrs used by serializer
#                     p.distance       = dist
#                     p.store_lat      = store_lat
#                     p.store_lon      = store_lon
#                     p.store_address  = store.address
#                     nearby.append(p)

#         # 🔔 Determine which prescriptions already responded by this store
#         responded_ids = set(
#             PrescriptionResponse.objects.filter(
#                 store=store, prescription_id__in=[p.id for p in nearby]
#             ).values_list('prescription_id', flat=True)
#         )
#         for p in nearby:
#             p.has_responded = p.id in responded_ids   # Serializer will read this

#         # 📄 Pagination + serialization
#         paginator  = self.pagination_class()
#         page       = paginator.paginate_queryset(nearby, request)
#         serializer = PrescriptionSerializer(page, many=True)

#         return paginator.get_paginated_response(serializer.data)
class NearbyPrescriptionsView(APIView):
    authentication_classes = [StoreTokenAuthentication]
    permission_classes     = [IsAuthenticated]
    pagination_class       = CustomPagination

    def get(self, request, *args, **kwargs):
        from django.core.cache import cache
        import pickle

        store = request.user

        if not store.is_active:
            return Response({"error": "Store is not active."}, status=403)
        if not store.latitude or not store.longitude:
            return Response({"error": "Store latitude and longitude are not available."}, status=400)

        store_lat, store_lon = store.latitude, store.longitude

        # 🔍 Search/filter params
        search_query = request.query_params.get('search')
        start_date   = request.query_params.get('start_date')
        end_date     = request.query_params.get('end_date')
        page         = request.query_params.get('page', '1')

        # ⚡ Redis Cache Check
        # Skip cache for search/date-filter requests (dynamic results)
        use_cache = not search_query and not start_date and not end_date
        cache_key = None

        if use_cache:
            store_version = cache.get(f"store_{store.id}_cache_version", 0)
            geo_prefix = store.geohash[:4] if store.geohash else f"{round(store_lat,2)}_{round(store_lon,2)}"
            today_str  = timezone.now().date().isoformat()
            cache_key  = f"nearby_rx:store_{store.id}:v{store_version}:{geo_prefix}:{today_str}:page_{page}"
            cached = cache.get(cache_key)
            if cached is not None:
                # ✅ Cache HIT — return instantly without any DB query
                return Response(cached)

        # ── DB Query (Cache MISS or dynamic request) ──────────────────────

        # 🔍 Get prescriptions sent to this store
        target_ids = list(PrescriptionTargetStore.objects.filter(store=store).values_list('prescription_id', flat=True))

        # 🔄 Base queryset: either assigned or nearby (latest first)
        prescriptions = Prescription.objects.filter(
            Q(id__in=target_ids) |
            (
                Q(latitude__isnull=False) & 
                Q(longitude__isnull=False)
            )
        ).order_by('-uploaded_at')

        # 🔍 Search
        if search_query:
            prescriptions = prescriptions.filter(
                Q(user__name__icontains=search_query) |
                Q(user_address__icontains=search_query)
            )

        # 📅 Date
        if start_date and end_date:
            try:
                start = datetime.strptime(start_date, "%Y-%m-%d")
                end   = datetime.strptime(end_date, "%Y-%m-%d")
                prescriptions = prescriptions.filter(uploaded_at__date__range=(start, end))
            except ValueError:
                return Response({"error": "Invalid date format. Use YYYY-MM-DD."}, status=400)
        else:
            # Default to today only
            today = timezone.now().date()
            prescriptions = prescriptions.filter(uploaded_at__date=today)

        # 🔑 GeoHash Shortlist: Instant pruning before PostGIS precision
        # Prefilter by a rough area (approx 20km box) to drastically reduce scan size
        if store.geohash:
            prescriptions = prescriptions.filter(
                Q(id__in=target_ids) |
                Q(geohash__startswith=store.geohash[:4])
            )

        # 📍 Optimized PostGIS Query: Filter and calculate distance in DB
        from django.contrib.gis.db.models.functions import Distance
        from django.contrib.gis.measure import D
        prescriptions = prescriptions.annotate(
            distance=Distance('location', store.location)
        )

        from django.db.models import Exists, OuterRef, Subquery, IntegerField
        
        # 🚀 Efficiently annotate all required fields in a single optimized query
        res_qs = PrescriptionResponse.objects.filter(prescription=OuterRef('pk'), store=store)
        thr_qs = ChatThread.objects.filter(prescription=OuterRef('pk'), store=store).values('id')[:1]

        prescriptions = prescriptions.annotate(
            has_responded=Exists(res_qs),
            response_id=Subquery(res_qs.values('id')[:1]),
            user_status=Subquery(res_qs.values('user_status')[:1]),
            delivery_option=Subquery(res_qs.values('delivery_option')[:1]),
            user_contact_note=Subquery(res_qs.values('user_contact_note')[:1]),
            store_contact_note=Subquery(res_qs.values('store_contact_note')[:1]),
            is_locked=Subquery(res_qs.values('is_locked')[:1]),
            is_unresponsive=Subquery(res_qs.values('is_unresponsive')[:1]),
            last_refresh_requested_at=Subquery(res_qs.values('last_refresh_requested_at')[:1]),
            stock_verified_at=Subquery(res_qs.values('stock_verified_at')[:1]),
            is_processing_started=Subquery(res_qs.values('is_processing_started')[:1]),
            is_packed=Subquery(res_qs.values('is_packed')[:1]),
            cancelled_by=Subquery(res_qs.values('cancelled_by')[:1]),
            cancel_reason=Subquery(res_qs.values('cancel_reason')[:1]),
            chat_thread_id=Subquery(thr_qs)
        ).filter(
            Q(id__in=target_ids) | 
            Q(location__distance_lte=(store.location, 15000)) # 🚀 Raw meters (Bypasses Django unit bug)
        ).distinct().select_related('user')  # ✅ FIXED: distinct() prevents duplicates when prescription matches both Q() conditions

        # 🧭 Priority Sort: Emergency First, then Latest First, then Distance
        # ✅ Python-level dedup as double safety (DB distinct already handles it)
        seen_ids = set()
        results = []
        for p in prescriptions:
            if p.id not in seen_ids:
                seen_ids.add(p.id)
                results.append(p)
        for p in results:
            p.store_lat = store.latitude
            p.store_lon = store.longitude
            p.store_address = store.address
            # distance is a Distance object, convert to km float for serializer
            p.distance_km_val = p.distance.km if p.distance else 999
            
        results.sort(key=lambda p: (p.status != 'emergency', -p.uploaded_at.timestamp(), p.distance_km_val))

        # 📄 Pagination & Result
        paginator = self.pagination_class()
        page_data = paginator.paginate_queryset(results, request)
        serializer = PrescriptionSerializer(page_data, many=True)
        response_data = paginator.get_paginated_response(serializer.data).data

        # 💾 Store in Redis cache (30 seconds TTL)
        # Short TTL ensures store sees new prescriptions quickly
        if use_cache and cache_key:
            cache.set(cache_key, response_data, timeout=30)

        return Response(response_data)



class SaveExpoPushTokenView(APIView):
    authentication_classes = [StoreTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        token = request.data.get("expo_push_token")
        user = request.user
        if token:
            user.expo_push_token = token
            user.save()
            return Response({"message": "Expo push token saved"})
        return Response({"error": "No token provided"}, status=400)

class SaveUserExpoPushTokenView(APIView):
    authentication_classes = [UserTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        token = request.data.get("expo_push_token")
        user = request.user

        if not token:
            return Response({"error": "No token provided"}, status=400)

        user.expo_push_token = token
        user.save(update_fields=["expo_push_token"])

        return Response({"message": "User expo push token saved"})
class UserListView(generics.ListAPIView):
    permission_classes = [AllowAny]  # Allow unauthenticated users to access login

    queryset = User.objects.all()
    serializer_class = UserSerializer
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter
    ]
    filterset_fields = ['pincode']
    search_fields = ['name', 'email', 'mobile', 'address']
    ordering_fields = ['name', 'id', 'pincode']
    ordering = ['id']

class UserDetailUpdateDeleteView(APIView):
    permission_classes = [AllowAny]  # Allow unauthenticated users to access login

    def get(self, request, pk):
        try:
            user = User.objects.get(pk=pk)
            serializer = UserSerializer(user)
            return Response(serializer.data)
        except User.DoesNotExist:
            return Response({"error": "User not found"}, status=404)

    def put(self, request, pk):
        try:
            user = User.objects.get(pk=pk)
            serializer = UserSerializer(user, data=request.data)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data)
            return Response(serializer.errors, status=400)
        except User.DoesNotExist:
            return Response({"error": "User not found"}, status=404)

    def delete(self, request, pk):
        try:
            user = User.objects.get(pk=pk)
            user.delete()
            return Response({"msg": "User deleted"})
        except User.DoesNotExist:
            return Response({"error": "User not found"}, status=404)

class StoreAuthentication(BaseAuthentication):
    permission_classes = [AllowAny]  # Allow unauthenticated users to access login

    def authenticate(self, request):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return None
        try:
            token = auth_header.split(' ')[1]
            store = Store.objects.get(token=token)
            return (store, None)
        except (IndexError, Store.DoesNotExist):
            return None

class StoreLogoutView(APIView):
    authentication_classes = [StoreTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        store = request.user
        store.token = None
        store.save()
        return Response({"msg": "Store Logout successful."})


class StoreRegisterView(APIView):
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser]

    def get_lat_lon(self, address):
        api_key = "pk.cbb40b1c742acc9020479ee5e647eb64"
        url = "https://us1.locationiq.com/v1/search.php"
        params = {
            'key': api_key,
            'q': address,
            'format': 'json',
            'limit': 1,
        }
        try:
            response = requests.get(url, params=params, timeout=5)
            response.raise_for_status()
            data = response.json()
            if data and isinstance(data, list) and len(data) > 0:
                lat = data[0].get('lat')
                lon = data[0].get('lon')
                if lat and lon:
                    return float(lat), float(lon)
        except requests.RequestException as e:
            print(f"LocationIQ API error: {e}")
        return None, None

    def post(self, request):
        try:
            serializer = StoreSerializer(data=request.data)
            if serializer.is_valid():
                address = serializer.validated_data['address']
                latitude, longitude = self.get_lat_lon(address)
                if latitude is None or longitude is None:
                    return Response({"error": "Invalid address"}, status=400)

                Store.objects.create(
                    name=serializer.validated_data['name'],
                    owner_name=serializer.validated_data['owner_name'],
                    mobile=serializer.validated_data['mobile'],
                    email=serializer.validated_data['email'],
                    address=address,
                    pincode=serializer.validated_data['pincode'],
                    gst_number=serializer.validated_data.get('gst_number'),
                    drug_license_number=serializer.validated_data.get('drug_license_number'),
                    store_license_document=serializer.validated_data.get('store_license_document'),
                    owner_id_proof=serializer.validated_data.get('owner_id_proof'),
                    store_image=serializer.validated_data.get('store_image'),
                    latitude=latitude,
                    longitude=longitude,
                    password=request.data['password'],
                )
                return Response({"msg": "Store registered successfully!"}, status=201)

            return Response(serializer.errors, status=400)

        except Exception as e:
            print("Unexpected error:", e)
            return Response({"error": "Internal server error"}, status=500)

class StoreLoginView(APIView):
    permission_classes = [AllowAny]  # Allow unauthenticated users to access login

    permission_classes = [AllowAny]  # Allow unauthenticated users to access login

    def post(self, request):
        serializer = StoreLoginSerializer(data=request.data)
        if serializer.is_valid():
            try:
                store = Store.objects.get(email=serializer.validated_data['email'])
                if store.check_password(serializer.validated_data['password']):
                    # Generate or reuse token
                    if not store.token:
                        store.token = str(uuid.uuid4())
                        store.save()
                    return Response({
                        "msg": "Login successful",
                        "store_id": store.id,
                        "token": store.token,
                        "user_type": "store"

                    })
                else:
                    return Response({"error": "Invalid credentials"}, status=401)
            except Store.DoesNotExist:
                return Response({"error": "Store not found"}, status=404)
        return Response(serializer.errors, status=400)

# class StoreMeView(APIView):
#     authentication_classes = [StoreTokenAuthentication]
#     permission_classes     = [IsAuthenticated]

#     def get(self, request, *args, **kwargs):
#         store = request.user            # authenticated Store instance
#         serializer = StoreMeSerializer(store, context={"request": request})
#         return Response(serializer.data)
# class StoreMeView(APIView):
#     authentication_classes = [StoreTokenAuthentication]
#     permission_classes     = [IsAuthenticated]
#     parser_classes         = [JSONParser]  # 👈 Add this line

#     def get(self, request, *args, **kwargs):
#         store = request.user
#         serializer = StoreMeSerializer(store, context={"request": request})
#         return Response(serializer.data)

#     def patch(self, request, *args, **kwargs):  # 👈 Add PATCH handler
#         store = request.user
#         serializer = StoreMeSerializer(store, data=request.data, partial=True)
#         if serializer.is_valid():
#             serializer.save()
#             return Response(serializer.data)
#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
class StoreMeView(APIView):
    authentication_classes = [StoreTokenAuthentication]
    permission_classes     = [IsAuthenticated]
    parser_classes         = [JSONParser, MultiPartParser, FormParser]   # JSON + multipart both

    # 1️⃣ GET profile
    def get(self, request, *args, **kwargs):
        store = request.user
        serializer = StoreMeSerializer(store, context={"request": request})
        return Response(serializer.data)


    def patch(self, request, *args, **kwargs):
     store = request.user
     data = request.data.copy()

     file_fields = ['store_license_document', 'owner_id_proof', 'store_image']

     for field in file_fields:
        if field in data and data[field] in [None, '', 'null', 'undefined']:
            getattr(store, field).delete(save=False)
            setattr(store, field, None)
            data.pop(field)

     serializer = StoreMeUpdateSerializer(store, data=data, partial=True)
     if serializer.is_valid():
        serializer.save()
        # ✅ response में GET serializer भेजें
        response_data = StoreMeSerializer(store, context={"request": request}).data
        return Response(response_data, status=200)
     return Response(serializer.errors, status=400)


    # 2️⃣ PATCH update / delete doc
    # def patch(self, request, *args, **kwargs):
    #     store = request.user
    #     data  = request.data.copy()

    #     # 🗑️ list all file fields that can be deleted
    #     file_fields = [
    #         'store_license_document',
    #         'owner_id_proof',
    #         'store_image',
    #     ]

    #     # 2a. delete requested files when value is null / '' / 'null'
    #     for field in file_fields:
    #         if field in data and (data[field] in [None, '', 'null', 'undefined']):
    #             getattr(store, field).delete(save=False)   # physically remove
    #             setattr(store, field, None)
    #             data.pop(field)  # remove so serializer won't complain

    #     # 2b. normal partial update (including new uploads)
    #     serializer = StoreMeSerializer(store, data=data, partial=True, context={'request': request})
    #     if serializer.is_valid():
    #         serializer.save()
    #         return Response(serializer.data, status=status.HTTP_200_OK)

    #     return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class StoreListView(generics.ListAPIView):
    permission_classes = [AllowAny]  # Allow unauthenticated users to access login

    queryset = Store.objects.all()
    serializer_class = StoreSerializer
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter
    ]
    filterset_fields = ['pincode']   # You can add more fields
    search_fields = ['name', 'owner_name', 'email', 'mobile', 'address']
    ordering_fields = ['name', 'id', 'pincode']
    ordering = ['id']
class StoreDetailUpdateDeleteView(APIView):
    permission_classes = [AllowAny]  # Allow unauthenticated users to access login

    def get(self, request, pk):
        try:
            store = Store.objects.get(pk=pk)
            serializer = StoreSerializer(store)
            return Response(serializer.data)
        except Store.DoesNotExist:
            return Response({"error": "Store not found"}, status=404)

    def put(self, request, pk):
        try:
            store = Store.objects.get(pk=pk)
            serializer = StoreSerializer(store, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data)
            return Response(serializer.errors, status=400)
        except Store.DoesNotExist:
            return Response({"error": "Store not found"}, status=404)

    def delete(self, request, pk):
        try:
            store = Store.objects.get(pk=pk)
            store.delete()
            return Response({"msg": "Store deleted"})
        except Store.DoesNotExist:
            return Response({"error": "Store not found"}, status=404)

class LocationSearchThrottle(UserRateThrottle):
    scope = 'location_search'

# L1 In-flight Cache Stampede Protection
_inflight_location_searches = {}

class LocationSearchView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [LocationSearchThrottle]

    def get(self, request):
        return async_to_sync(self._async_get)(request)

    async def _async_get(self, request):
        query = request.query_params.get('q', '').strip().lower() # 4. Cache Key Optimization (Normalize)
        if not query:
            return Response([], status=200)

        from django.conf import settings
        from asgiref.sync import sync_to_async
        import hashlib
        query_hash = hashlib.md5(query.encode('utf-8')).hexdigest()
        cache_key = f"location_search_{query_hash}"

        # 1. Check Redis Cache (Async Context Safe)
        cached_data = await sync_to_async(cache.get)(cache_key)
        if cached_data:
            return Response(cached_data, status=200)

        # 2. Cache Stampede Protection (Deduplicate concurrent identical requests)
        if cache_key in _inflight_location_searches:
            try:
                # Wait for the first request to fetch data
                data = await _inflight_location_searches[cache_key]
                return Response(data, status=200)
            except Exception:
                pass  # Fallback to fetching if the other request fails

        loop = asyncio.get_running_loop()
        future = loop.create_future()
        _inflight_location_searches[cache_key] = future

        data = []
        timeout_val = 3.0 # 2. Timeout Handling properly (3s)
        
        try:
            google_key = getattr(settings, 'GOOGLE_PLACES_API_KEY', None)
            mapbox_key = getattr(settings, 'MAPBOX_API_KEY', None)

            async with httpx.AsyncClient(timeout=timeout_val) as client: # 1. Blocking API Calls fix (Async)
                for attempt in range(2): # 3. Retry Logic
                    try:
                        if google_key:
                            url = f"https://maps.googleapis.com/maps/api/place/textsearch/json?query={query}&key={google_key}"
                            res = await client.get(url)
                            results = res.json().get('results', [])
                            for item in results[:5]: # 5. Result Limit Control
                                data.append({
                                    "place_id": item.get('place_id'),
                                    "display_name": item.get('formatted_address', item.get('name')),
                                    "lat": str(item['geometry']['location']['lat']),
                                    "lon": str(item['geometry']['location']['lng']),
                                })
                        
                        elif mapbox_key:
                            url = f"https://api.mapbox.com/geocoding/v5/mapbox.places/{query}.json?access_token={mapbox_key}&limit=5"
                            res = await client.get(url)
                            features = res.json().get('features', [])
                            for item in features:
                                data.append({
                                    "place_id": item.get('id'),
                                    "display_name": item.get('place_name'),
                                    "lat": str(item['center'][1]),
                                    "lon": str(item['center'][0]),
                                })
                        
                        else:
                            url = f"https://nominatim.openstreetmap.org/search?q={query}&format=json&addressdetails=1&limit=5&countrycodes=in"
                            headers = {
                                'User-Agent': 'AarxElite/1.0',
                                'Referer': settings.ALLOWED_HOSTS[0] if settings.ALLOWED_HOSTS else 'https://aarx.elite.in',
                            }
                            res = await client.get(url, headers=headers)
                            nominatim_data = res.json()
                            for item in nominatim_data:
                                data.append({
                                    "place_id": str(item.get('place_id')),
                                    "display_name": item.get('display_name'),
                                    "lat": item.get('lat'),
                                    "lon": item.get('lon'),
                                })
                        
                        if data: break # Success, break retry loop

                    except (httpx.RequestError, httpx.TimeoutException) as exc:
                        logger.warning(f"Attempt {attempt + 1} failed for {query}: {exc}")
                        if attempt == 1: raise # Re-raise on last attempt

            # 3. Store in Redis Cache for 24 hours (Async Safe)
            if data:
                await sync_to_async(cache.set)(cache_key, data, timeout=60*60*24)
                
            future.set_result(data)

            return Response(data, status=200)

        except Exception as e:
            if not future.done():
                future.set_exception(e)
            logger.error(f"Location search failure for {query}: {e}") # 6. Logging System
            return Response({"error": "Failed to fetch suggestions"}, status=500)
            _inflight_location_searches.pop(cache_key, None)

# --- Chat API Views ---


class ChatInboxView(APIView):
    authentication_classes = [StoreTokenAuthentication, UserTokenAuthentication]
    # permission_classes = [IsAuthenticated]    
    def get(self, request):
        user = request.user
        
        # 🚀 Production Optimization: Queryset Prefetching
        # To avoid N+1 queries for the latest_message, we find the latest message ID per thread
        from django.db.models import Max, OuterRef, Subquery
        
        if hasattr(user, 'owner_name'):
            base_threads = ChatThread.objects.filter(store=user)
        else:
            base_threads = ChatThread.objects.filter(user=user)

        # Annotate latest message ID to prefetch precisely what we need
        latest_msg_id_qs = ChatMessage.objects.filter(thread=OuterRef('pk')).order_by('-created_at').values('id')[:1]
        
        threads = base_threads.annotate(
            latest_msg_id=Subquery(latest_msg_id_qs)
        ).select_related('user', 'store', 'prescription').order_by('-updated_at')

        # Prefetch only the latest messages
        latest_ids = [t.latest_msg_id for t in threads if t.latest_msg_id]
        latest_msgs = {m.id: m for m in ChatMessage.objects.filter(id__in=latest_ids)}
        
        # Attach to threads (so serializer can find them without querying)
        for t in threads:
            t.prefetched_latest_message = latest_msgs.get(t.latest_msg_id)

        serializer = ChatThreadSerializer(threads, many=True, context={'request': request})
        return Response(serializer.data, status=200)

class ChatThreadMessagesView(APIView):
    authentication_classes = [StoreTokenAuthentication, UserTokenAuthentication]
    permission_classes = [IsAuthenticated]    

    def get(self, request, thread_id):
        try:
            thread = ChatThread.objects.get(id=thread_id)
        except ChatThread.DoesNotExist:
            return Response({"error": "Thread not found"}, status=404)
            
        messages = thread.messages.all().order_by('-created_at')
        paginator = PageNumberPagination()
        paginator.page_size = 50
        page = paginator.paginate_queryset(messages, request)
        
        # Mark as read for the receiver
        user_type = 'store' if hasattr(request.user, 'owner_name') else 'user'
        unread = thread.messages.filter(is_read=False).exclude(sender_type=user_type)
        unread.update(is_read=True)

        serializer = ChatMessageSerializer(page, many=True)
        response = paginator.get_paginated_response(serializer.data)
        
        # Add thread status
        thread_serializer = ChatThreadSerializer(thread, context={'request': request})
        response.data['other_online'] = thread_serializer.data.get('other_online')
        response.data['other_last_seen'] = thread_serializer.data.get('other_last_seen')
        response.data['prescription_id'] = thread_serializer.data.get('prescription_id')
        response.data['prescription_image'] = thread_serializer.data.get('prescription_image')

        return response

class ChatMessageMediaUploadView(APIView):
    authentication_classes = [StoreTokenAuthentication, UserTokenAuthentication]
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, thread_id):
        print(f"DEBUG: ChatMessageMediaUploadView.post reached for thread_id={thread_id}")
        try:
            thread = ChatThread.objects.get(id=thread_id)
        except ChatThread.DoesNotExist:
            return Response({"error": "Thread not found"}, status=404)

        user = request.user
        user_type = 'store' if hasattr(request.user, 'owner_name') else 'user'

        # sender_type = get_sender_type(user)

        image = request.FILES.get('image')
        video = request.FILES.get('video')
        reply_to_id = request.data.get('reply_to_id')

        if not image and not video:
            return Response({"error": "No media provided"}, status=400)

        msg = ChatMessage.objects.create(
            thread=thread,
            sender_type=user_type,
            image=image,
            video=video,
            reply_to_id=reply_to_id,
            is_read=False
        )

        image_url = request.build_absolute_uri(msg.image.url) if msg.image else None
        video_url = request.build_absolute_uri(msg.video.url) if msg.video else None

        # 🔥 WebSocket Broadcast
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f'chat_{thread_id}',
            {
                'type': 'chat_message',
                'id': msg.id,
                'message': "",
                'sender_type': user_type,
                'sender_id': user.id,
                'created_at': msg.created_at.isoformat(),
                'image': image_url,
                'video': video_url,
                'is_read': False,
                'reply_to': msg.reply_to_id,
                'reply_to_text': msg.reply_to.text[:50] if msg.reply_to else None
            }
        )

        return Response(ChatMessageSerializer(msg).data, status=201)
# class ChatMessageMediaUploadView(APIView):
#     authentication_classes = [StoreTokenAuthentication, UserTokenAuthentication]
#     permission_classes = [IsAuthenticated]
#     parser_classes = [MultiPartParser, FormParser]

#     def post(self, request, thread_id):
#         try:
#             thread = ChatThread.objects.get(id=thread_id)
#         except ChatThread.DoesNotExist:
#             return Response({"error": "Thread not found"}, status=status.HTTP_404_NOT_FOUND)

#         sender_type = 'user' if getattr(request.user, 'is_user', False) else 'store'
#         image = request.FILES.get('image')
#         video = request.FILES.get('video')
#         reply_to_id = request.data.get('reply_to_id')

#         if not image and not video:
#             return Response({"error": "No media provided"}, status=status.HTTP_400_BAD_REQUEST)

#         msg = ChatMessage.objects.create(
#             thread=thread,
#             sender_type=sender_type,
#             image=image,
#             video=video,
#             reply_to_id=reply_to_id,
#             is_read=False
#         )
#         thread.save()

#         # Broadcast via Channels
#         channel_layer = get_channel_layer()
#         async_to_sync(channel_layer.group_send)(
#             f'chat_{thread_id}',
#             {
#                 'type': 'chat_message',
#                 'id': msg.id,
#                 'message': "",
#                 'sender_type': sender_type,
#                 'sender_id': request.user.id,
#                 'created_at': msg.created_at.isoformat(),
#                 'image': request.build_absolute_uri(msg.image.url) if msg.image else None,
#                 'video': request.build_absolute_uri(msg.video.url) if msg.video else None,
#                 'is_read': False,
#                 'reply_to': msg.reply_to_id,
#                 'reply_to_text': msg.reply_to.text[:50] if msg.reply_to else None
#             }
#         )

#         serializer = ChatMessageSerializer(msg)
#         return Response(serializer.data, status=status.HTTP_201_CREATED)

class ChatInitView(APIView):
    authentication_classes = [StoreTokenAuthentication, UserTokenAuthentication]
    permission_classes = [IsAuthenticated]    

    def post(self, request):
        store_id = request.data.get('store_id')
        user_id = request.data.get('user_id')
        prescription_id = request.data.get('prescription_id')

        user = request.user
        
        if hasattr(user, 'owner_name'): # True if Store
            u_id = user_id
            s_id = user.id
        else: # Normal User
            u_id = user.id
            s_id = store_id

        if not u_id or not s_id:
            return Response({"error": "Both user_id and store_id are required context."}, status=400)

        # ✅ Distinction between Lookup and Creation
        initial_text = request.data.get('text')

        if initial_text:
            # 🔨 Creation Mode (Strictly on first message)
            thread, created = ChatThread.objects.get_or_create(
                user_id=u_id,
                store_id=s_id,
                prescription_id=prescription_id
            )
            user_type = 'store' if hasattr(user, 'owner_name') else 'user'
            ChatMessage.objects.create(
                thread=thread,
                sender_type=user_type,
                text=initial_text,
                is_read=False
            )
            # Update updated_at
            from django.utils import timezone
            thread.updated_at = timezone.now()
            thread.save()
            
            serializer = ChatThreadSerializer(thread)
            return Response(serializer.data, status=201)
        else:
            # 🔍 Lookup Mode (Navigation Resolution)
            # We ONLY look for existing threads, we DO NOT create.
            thread = ChatThread.objects.filter(
                user_id=u_id,
                store_id=s_id,
                prescription_id=prescription_id
            ).first()
            
            if thread:
                serializer = ChatThreadSerializer(thread)
                return Response(serializer.data, status=200)
            else:
                # No thread exists yet - this is expected in lazy navigation
                return Response({"id": None, "message": "No existing thread."}, status=200)



class ChatAudioUploadView(APIView):
    authentication_classes = [StoreTokenAuthentication, UserTokenAuthentication]
    permission_classes = [IsAuthenticated]    
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, thread_id):
        try:
            thread = ChatThread.objects.get(id=thread_id)
        except ChatThread.DoesNotExist:
            return Response({"error": "Thread not found"}, status=404)

        user = request.user
        sender_type = 'store' if hasattr(user, 'owner_name') else 'user'
        
        audio_file = request.FILES.get('audio')
        if not audio_file:
            return Response({"error": "No audio file provided"}, status=400)

        # Create message
        msg = ChatMessage.objects.create(
            thread=thread,
            sender_type=sender_type,
            audio=audio_file,
            text=""
        )
        thread.save()

        # Build absolute URI for audio properly
        audio_url = request.build_absolute_uri(msg.audio.url) if msg.audio else None

        # Broadcast via Channels
        channel_layer = get_channel_layer()
        room_group_name = f'chat_{thread_id}'
        async_to_sync(channel_layer.group_send)(
            room_group_name,
            {
                'type': 'chat_message',
                'id': msg.id,
                'message': '',
                'sender_type': sender_type,
                'sender_id': user.id,
                'created_at': msg.created_at.isoformat(),
                'audio': audio_url,
                'is_read': False
            }
        )

        serializer = ChatMessageSerializer(msg)
        return Response(serializer.data, status=201)

class SubmitRatingView(APIView):
    """
    Submit or update a rating for an order.
    Rules:
    - Must be within 48h of order completion/cancellation.
    - Only 1 edit allowed within 10 min.
    """
    authentication_classes = [StoreTokenAuthentication, UserTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        order_id = request.data.get('order_id')
        rating_val = request.data.get('rating')
        review = request.data.get('review', '')
        tags = request.data.get('tags', [])

        if not order_id or not rating_val:
            return Response({"error": "order_id and rating are required."}, status=400)

        try:
            order = PrescriptionResponse.objects.get(id=order_id)
        except PrescriptionResponse.DoesNotExist:
            return Response({"error": "Order not found."}, status=404)

        # Determine who is giving the rating
        if isinstance(request.user, User):
            if order.user != request.user:
                return Response({"error": "You are not authorized to rate this order."}, status=403)
            given_by = 'user'
            target_type = 'store'
        elif isinstance(request.user, Store):
            if order.store != request.user:
                return Response({"error": "You are not authorized to rate this customer."}, status=403)
            given_by = 'store'
            target_type = 'user'
        else:
            return Response({"error": "Unknown user type."}, status=403)

        # Check for existing rating
        existing_rating = Rating.objects.filter(order=order, given_by=given_by).first()
        
        if existing_rating:
            # Check 10-minute edit rule
            elapsed = (timezone.now() - existing_rating.created_at).total_seconds()
            if elapsed > 600: # 10 minutes
                return Response({"error": "Rating can only be edited within 10 minutes of creation."}, status=400)
            
            if existing_rating.is_edited:
                return Response({"error": "Rating can only be edited once."}, status=400)

            serializer = RatingSerializer(existing_rating, data={
                'rating': rating_val,
                'review': review,
                'tags': tags,
                'is_edited': True
            }, partial=True)
        else:
            serializer = RatingSerializer(data={
                'order': order.id,
                'given_by': given_by,
                'target_type': target_type,
                'rating': rating_val,
                'review': review,
                'tags': tags
            })

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=201 if not existing_rating else 200)
        
        return Response(serializer.errors, status=400)

class PendingRatingsView(APIView):
    """
    Get a list of orders that are eligible for rating but haven't been rated yet.
    """
    authentication_classes = [StoreTokenAuthentication, UserTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        now = timezone.now()
        window = now - timedelta(hours=48)

        if isinstance(request.user, User):
            # Orders for this user, completed/cancelled within 48h, not rated by user
            pending = PrescriptionResponse.objects.filter(
                user=request.user,
                user_status__in=['completed', 'cancelled'],
                updated_at__gte=window
            ).exclude(
                ratings__given_by='user'
            ).order_by('-updated_at')
            
        elif isinstance(request.user, Store):
            # Orders for this store, completed/cancelled within 48h, not rated by store
            pending = PrescriptionResponse.objects.filter(
                store=request.user,
                user_status__in=['completed', 'cancelled'],
                updated_at__gte=window
            ).exclude(
                ratings__given_by='store'
            ).order_by('-updated_at')
        else:
            return Response({"error": "Unknown user type."}, status=403)

        serializer = PrescriptionResponseSerializer(pending, many=True)
        return Response(serializer.data)

class StoreReviewsView(APIView):
    authentication_classes = [UserTokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, store_id):
        # Find all ratings where target_type is 'store'
        ratings = Rating.objects.filter(target_type='store', order__store_id=store_id).order_by('-created_at')
        
        data = []
        for r in ratings:
            data.append({
                "id": r.id,
                "rating": r.rating,
                "review": r.review,
                "tags": r.tags,
                "created_at": r.created_at,
                "user_name": r.order.user.name if r.order.user else "Anonymous"
            })
            
        return Response(data, status=200)

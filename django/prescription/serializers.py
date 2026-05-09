# from rest_framework import serializers
# from .models import Prescription

# class PrescriptionSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Prescription
#         fields = ['id', 'image', 'uploaded_at']

from rest_framework import serializers
from .models import Prescription, Store,User,PrescriptionResponse,PrescriptionResponseMedicine,StoreReportNote, PrescriptionTargetStore, Rating


class PrescriptionSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    user_mobile = serializers.CharField(source='user.mobile', read_only=True)
    user_contact_note = serializers.SerializerMethodField()
    store_contact_note = serializers.SerializerMethodField()
    chat_thread_id = serializers.IntegerField(read_only=True, required=False)
    is_locked = serializers.SerializerMethodField()
    is_unresponsive = serializers.SerializerMethodField()
    last_refresh_requested_at = serializers.SerializerMethodField()
    stock_verified_at = serializers.SerializerMethodField()
    response_id = serializers.SerializerMethodField()
    user_rating = serializers.SerializerMethodField()
    store_rating = serializers.SerializerMethodField()
    is_processing_started = serializers.SerializerMethodField()
    is_packed = serializers.SerializerMethodField()
    cancelled_by = serializers.SerializerMethodField()
    cancel_reason = serializers.SerializerMethodField()




    # user_address = serializers.SerializerMethodField()
    store_latitude = serializers.SerializerMethodField()
    store_longitude = serializers.SerializerMethodField()
    store_address = serializers.SerializerMethodField()
    distance_km = serializers.SerializerMethodField()
    user_address = serializers.CharField(allow_blank=True, required=False)
    has_responded = serializers.SerializerMethodField()
    user_status = serializers.SerializerMethodField()  # 👈 Add this line
    delivery_option = serializers.SerializerMethodField()
    target_stores = serializers.SerializerMethodField()  # ✅ ADDED


    class Meta:
        model = Prescription
        fields = [
            'id', 'image', 'uploaded_at', 'latitude', 'longitude',
            'user_name', 'user_id', 'user_address',
            'store_latitude', 'store_longitude', 'store_address','user_mobile',
            'distance_km','has_responded','status','user_status','user_contact_note','store_contact_note','target_stores',
            'chat_thread_id', 'delivery_option', 'response_id',
            'is_locked', 'is_unresponsive', 'last_refresh_requested_at', 'stock_verified_at',
            'is_processing_started', 'is_packed', 'user_rating', 'store_rating',
            'cancelled_by', 'cancel_reason'
        ]
    def get_cancelled_by(self, obj):
        return getattr(obj, 'cancelled_by', None)
    
    def get_cancel_reason(self, obj):
        return getattr(obj, 'cancel_reason', None)
    def get_user_contact_note(self, obj):
        return getattr(obj, 'user_contact_note', None)
    
    def get_delivery_option(self, obj):
        return getattr(obj, 'delivery_option', None)
    # def get_store_contact_note(self, obj):
    #     return getattr(obj, 'user_contact_note', None)
    def get_store_contact_note(self, obj):
        latest_note = StoreReportNote.objects.filter(response__prescription=obj).order_by('-created_at').first()
        return latest_note.note if latest_note else None

    # def get_target_stores(self, obj):
    #     return [
    #         {"id": pts.store.id, "name": pts.store.name} 
    #         for pts in obj.target_stores.all()
    #     ]
    def get_target_stores(self, obj):
        return [
            {
                "store_id": ts.store.id,
                "store_name": ts.store.name,
                "store_mobile": ts.store.mobile,
                "store_address": ts.store.address,
                "store_latitude": ts.store.latitude,
                "store_longitude": ts.store.longitude,
            }
            for ts in obj.target_stores.all()
        ]

    def get_user_name(self, obj):
        return obj.user.name if obj.user else None
        
    def get_user_status(self, obj):
        return getattr(obj, 'user_status', None)

    def get_user_address(self, obj):
        return obj.address

    def get_store_latitude(self, obj):
        return getattr(obj, 'store_lat', None)

    def get_store_longitude(self, obj):
        return getattr(obj, 'store_lon', None)

    def get_store_address(self, obj):
        return getattr(obj, 'store_address', None)

    def get_has_responded(self, obj):
        return getattr(obj, 'has_responded', False)

    def get_response_id(self, obj):
        return getattr(obj, 'response_id', None)

    def get_is_locked(self, obj):
        return getattr(obj, 'is_locked', None)

    def get_is_unresponsive(self, obj):
        return getattr(obj, 'is_unresponsive', None)

    def get_is_processing_started(self, obj):
        return getattr(obj, 'is_processing_started', None)

    def get_is_packed(self, obj):
        return getattr(obj, 'is_packed', None)

    def get_last_refresh_requested_at(self, obj):
        return getattr(obj, 'last_refresh_requested_at', None)

    def get_user_rating(self, obj):
        rid = getattr(obj, 'response_id', None)
        if not rid: return None
        rating = Rating.objects.filter(order_id=rid, given_by='user').first()
        return RatingSerializer(rating).data if rating else None

    def get_store_rating(self, obj):
        rid = getattr(obj, 'response_id', None)
        if not rid: return None
        rating = Rating.objects.filter(order_id=rid, given_by='store').first()
        return RatingSerializer(rating).data if rating else None

    def get_stock_verified_at(self, obj):
        return getattr(obj, 'stock_verified_at', None)

    def get_distance_km(self, obj):
        distance = getattr(obj, 'distance', None)
        if distance is None:
            return None
        
        # 📏 Handle both Distance objects (from PostGIS) and legacy floats
        from django.contrib.gis.measure import Distance as DistanceObj
        val_km = distance.km if isinstance(distance, DistanceObj) else float(distance)
        
        if val_km < 1:
            return f"{round(val_km * 1000)} meters"
        return f"{round(val_km, 2)} km"


class PrescriptionResponseMedicineSerializer(serializers.ModelSerializer):
    class Meta:
        model = PrescriptionResponseMedicine
        fields = ['medicine_name', 'price', 'is_available', 'medicine_brand', 'medicine_type']


class PrescriptionResponseSerializer(serializers.ModelSerializer):
    store_contact_note = serializers.SerializerMethodField()  # ✅ use this instead of CharField
    chat_thread_id = serializers.IntegerField(read_only=True, required=False)

    distance_km = serializers.SerializerMethodField()
    medicines = PrescriptionResponseMedicineSerializer(many=True, read_only=True)
    user_name = serializers.CharField(source='prescription.user', read_only=True)
    user_address = serializers.CharField(source='prescription.user_address', read_only=True)  # ✅ correct
    user_contact = serializers.CharField(source='prescription.user.mobile', read_only=True)
    is_store_verified = serializers.SerializerMethodField()
    is_store_active = serializers.SerializerMethodField()
    is_ratable = serializers.BooleanField(read_only=True)
    user_rating = serializers.SerializerMethodField()
    store_rating = serializers.SerializerMethodField()
    smart_tags    = serializers.SerializerMethodField()
    store_badges   = serializers.SerializerMethodField()
    quality_score = serializers.SerializerMethodField()
    trust_signal   = serializers.SerializerMethodField()

    class Meta:
        model = PrescriptionResponse
        fields = [
            'id', 'total_amount', 'prescription', 'user', 'response_text', 'image',
            'store', 'store_name', 'store_contact', 'created_at', 'updated_at',
            'store_latitude', 'store_longitude', 'store_address', 'distance_km','user_name', 'user_address', 'user_contact',
            'medicines', 'is_store_verified', 'is_store_active',  'user_status', 'store_contact_note',
            'chat_thread_id', 'delivery_option', 'stock_verified_at', 'quotation_scenario',
            'is_locked', 'is_unresponsive', 'response_version', 'last_refresh_requested_at',
            'is_processing_started', 'is_packed',
            'is_ratable', 'user_rating', 'store_rating',
            'store_overall_rating', 'store_total_ratings',
            'cancelled_by', 'cancel_reason',
            'quality_score', 'smart_tags', 'store_badges', 'trust_signal'
        ]

    store_overall_rating = serializers.SerializerMethodField()
    store_total_ratings = serializers.SerializerMethodField()


    def validate(self, data):
        # 🛡️ Layer 2 Protection: Serializer Level Guard
        if self.instance and self.instance.is_locked:
            # Check if any "deal-breaking" fields are being changed
            # In a bulletproof system, once locked, we block all general updates via this serializer
            deal_breaking_fields = ['total_amount', 'medicines', 'response_text']
            for field in deal_breaking_fields:
                if field in data:
                    raise serializers.ValidationError(f"Cannot modify {field} on a LOCKED order.")
        return data
    def get_store_contact_note(self, obj):
        # 🚀 Production Optimization: Use prefetched note if available
        note = getattr(obj, 'prefetched_store_note', None)
        if note:
            return note
            
        try:
            note_obj = StoreReportNote.objects.filter(response=obj).last()
            if note_obj:
                return note_obj.note
            return None
        except Exception as e:
            return None
        #     def get_store_contact_notes(self, obj): //sgle note distil store pathvlele
        # notes = StoreReportNote.objects.filter(response=obj)
        # return StoreReportNoteSerializer(notes, many=True).data
    def get_distance_km(self, obj):
        distance_val = getattr(obj, 'distance_km', None)
        if distance_val is None:
            return None
        elif distance_val < 1:
            return f"{round(distance_val * 1000)} meters"
        else:
            return f"{round(distance_val, 2)} km"

    def get_is_store_verified(self, obj):
        return obj.store.is_verified

    def get_is_store_active(self, obj):
        return obj.store.is_active

    def get_user_rating(self, obj):
        rating = obj.ratings.filter(given_by='user').first()
        if rating:
            return RatingSerializer(rating).data
        return None

    def get_store_rating(self, obj):
        rating = obj.ratings.filter(given_by='store').first()
        if rating:
            return RatingSerializer(rating).data
        return None

    def get_store_overall_rating(self, obj):
        if not obj.store: return 0.0
        return round(float(obj.store.average_rating), 1)

    def get_store_total_ratings(self, obj):
        if not obj.store: return 0
        return Rating.objects.filter(target_type='store', order__store=obj.store).count()

    def get_quotation_scenario(self, obj):
        if not obj.quotation_scenario:
            return "NOT SPECIFIED"
        
        mapping = {
            'exact_brand': 'PRESCRIBED BRANDS',
            'all_generic': 'ALL GENERICS',
            'mixed': 'BRANDS + GENERICS',
            'substitutes': 'ALT. BRAND OPTIONS',
            'partial': 'SOME ITEMS AVAILABLE',
        }
        return mapping.get(obj.quotation_scenario, str(obj.quotation_scenario).upper().replace('_', ' '))

    def get_quality_score(self, obj):
        return getattr(obj, 'quality_score', 0.0)
        
    def get_trust_signal(self, obj):
        store = obj.store
        if not store: return None
        return store.social_proof

    def get_smart_tags(self, obj):
        return getattr(obj, 'smart_tags', [])

    def get_store_badges(self, obj):
        if not obj.store: return []
        from .utils.ranking import get_store_badges
        return get_store_badges(obj.store)

class RatingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rating
        fields = ['id', 'order', 'given_by', 'target_type', 'rating', 'review', 'tags', 'is_edited', 'created_at', 'updated_at']
        read_only_fields = ['is_edited', 'created_at', 'updated_at']

    def validate(self, data):
        # Only validate on create
        if not self.instance:
            order = data.get('order')
            given_by = data.get('given_by')
            
            # Check if order is ratable
            if not order.is_ratable:
                raise serializers.ValidationError("Order is not eligible for rating (must be completed/cancelled and within 48h).")
            
            # Check if already rated by this side
            if Rating.objects.filter(order=order, given_by=given_by).exists():
                raise serializers.ValidationError("You have already rated this order.")
        
        return data



class StoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Store
        # fields = ['id', 'name', 'owner_name', 'mobile', 'email', 'address', 'pincode']
        fields = [
            'id', 'name', 'owner_name', 'mobile', 'email', 'address', 'pincode',
            'gst_number', 'drug_license_number', 'store_license_document',
            'owner_id_proof', 'store_image', 'is_verified', 'is_active', 'latitude', 'longitude'
        ]

class StoreLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField()


# class UserSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = User
#         fields = ['id', 'name', 'mobile', 'email', 'address', 'pincode']
class UserSerializer(serializers.ModelSerializer):
    profile_completion_percent = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id',
            'name',
            'mobile',
            'email',
            'address',
            'pincode',
            'profile_completion_percent',  # ✅ Add this line
        ]

    def get_profile_completion_percent(self, obj):
        total_fields = 4  # Fields we want to consider
        filled = 0

        if obj.name: filled += 1
        if obj.mobile: filled += 1
        if obj.email: filled += 1
        if obj.address: filled += 1

        return int((filled / total_fields) * 100)

class UserLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField()



class StoreMeSerializer(serializers.ModelSerializer):
    store_license_document = serializers.SerializerMethodField()
    owner_id_proof         = serializers.SerializerMethodField()
    store_image            = serializers.SerializerMethodField()
    store_document         = serializers.SerializerMethodField()
    profile_completion_percent = serializers.SerializerMethodField()
    badges = serializers.SerializerMethodField()
    fulfillment_rate = serializers.SerializerMethodField()
    win_rate = serializers.SerializerMethodField()
    avg_delivery_time = serializers.IntegerField(source='avg_delivery_time_mins', read_only=True)
    badge_progress = serializers.SerializerMethodField()

    class Meta:
        model  = Store
        fields = [
            "id",
            "name",
            "owner_name",
            "mobile",
            "email",
            "address",
            "pincode",
            "gst_number",
            "drug_license_number",
            "store_license_document",
            "owner_id_proof",
            "store_image",
            "store_document",
            "is_verified",
            "is_active",
            "profile_completion_percent",
            "quality_score",
            "badges",
            "fulfillment_rate",
            "win_rate",
            "avg_delivery_time",
            "badge_progress",
        ]

    def _abs_url(self, obj, field_name):
        file_field = getattr(obj, field_name)
        request    = self.context.get("request")
        if file_field and file_field.name and request:
            return request.build_absolute_uri(file_field.url)
        return None

    def get_store_license_document(self, obj):
        return self._abs_url(obj, "store_license_document")

    def get_owner_id_proof(self, obj):
        return self._abs_url(obj, "owner_id_proof")

    def get_store_image(self, obj):
        return self._abs_url(obj, "store_image")

    def get_store_document(self, obj):
        return self._abs_url(obj, "document")

    def get_profile_completion_percent(self, obj):
        # ✅ Required fields
        fields_to_check = [
            obj.name,
            obj.owner_name,
            obj.mobile,
            obj.email,
            obj.address,
            obj.pincode,
            obj.gst_number if obj.gst_number and obj.gst_number != 'NA' else None,
            obj.drug_license_number if obj.drug_license_number and obj.drug_license_number != 'UNKNOWN' else None,
            obj.store_license_document.name if obj.store_license_document else None,
            obj.owner_id_proof.name if obj.owner_id_proof else None,
            obj.store_image.name if obj.store_image else None,  # ✅ included
        ]

        filled = len([f for f in fields_to_check if f])
        total_required = len(fields_to_check)

        percent = int((filled / total_required) * 100)
        return percent

    def get_badges(self, obj):
        from .utils.ranking import get_store_badges
        return get_store_badges(obj)

    def get_fulfillment_rate(self, obj):
        return obj.fulfillment_rate
        
    def get_win_rate(self, obj):
        return obj.get_win_rate()
        
    def get_badge_progress(self, obj):
        progress = []
        # Reliable Badge Progress
        progress.append({
            "name": "Reliable",
            "current": obj.fulfillment_rate,
            "target": 90,
            "unit": "%"
        })
        # Top Seller Progress
        progress.append({
            "name": "Top Seller",
            "current": obj.repeat_order_count,
            "target": 10,
            "unit": "repeats"
        })
        return progress



# ✅ PATCH में इस्तेमाल करें
class StoreMeUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Store
        fields = [
            "name", "owner_name", "mobile", "email", "address", "pincode",
            "gst_number", "drug_license_number",
            "store_license_document", "owner_id_proof", "store_image", "document"
        ]

from .models import ChatThread, ChatMessage

class ChatMessageSerializer(serializers.ModelSerializer):
    reply_to_text = serializers.SerializerMethodField()
    
    class Meta:
        model = ChatMessage
        fields = [
            'id', 'sender_type', 'text', 'audio', 'image', 'video', 'is_read', 'created_at',
            'is_edited', 'is_deleted_for_everyone', 'deleted_by_user', 'deleted_by_store',
            'reply_to', 'reply_to_text'
        ]

    def get_reply_to_text(self, obj):
        if obj.reply_to:
            return obj.reply_to.text[:50] + "..." if obj.reply_to.text and len(obj.reply_to.text) > 50 else obj.reply_to.text
        return None

class ChatThreadSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.name', read_only=True)
    store_name = serializers.CharField(source='store.name', read_only=True)
    latest_message = serializers.SerializerMethodField()
    prescription_id = serializers.IntegerField(source='prescription.id', read_only=True)
    prescription_image = serializers.SerializerMethodField()
    
    # Other participant status
    other_online = serializers.SerializerMethodField()
    other_last_seen = serializers.SerializerMethodField()

    class Meta:
        model = ChatThread
        fields = [
            'id', 'user_id', 'user_name', 'store_id', 'store_name', 
            'prescription_id', 'prescription_image', 'updated_at', 'latest_message',
            'other_online', 'other_last_seen'
        ]

    def get_latest_message(self, obj):
        # 🚀 Production Optimization: Use prefetched message if available
        latest = getattr(obj, 'prefetched_latest_message', None)
        if not latest:
            latest = obj.messages.order_by('-created_at').first()
            
        if latest:
            return ChatMessageSerializer(latest).data
        return None

    def get_prescription_image(self, obj):
        if obj.prescription and obj.prescription.image:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.prescription.image.url)
            return obj.prescription.image.url
        return None

    def _get_other_participant(self, obj):
        request = self.context.get('request')
        if not request: return None
        user = request.user
        # Stores have owner_name, Users do not.
        if hasattr(user, 'owner_name'):
            # I am the store, the "other" is the user
            return obj.user
        else:
            # I am the user, the "other" is the store
            return obj.store

    def get_other_online(self, obj):
        other = self._get_other_participant(obj)
        return other.is_online if other else False

    def get_other_last_seen(self, obj):
        other = self._get_other_participant(obj)
        return other.last_seen.isoformat() if other else None

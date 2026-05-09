# from django.db import models

# class Prescription(models.Model):
#     image = models.ImageField(upload_to='prescriptions/')
#     uploaded_at = models.DateTimeField(auto_now_add=True)

#     def __str__(self):
#         return f"Prescription {self.id}"
    # null=True,
    #     blank=True
from django.contrib.gis.db import models
from django.contrib.gis.geos import Point
from django.contrib.auth.hashers import make_password, check_password
import uuid
import geohash
from django.utils import timezone

from rest_framework.authtoken.models import Token

from django.contrib.auth.hashers import make_password, check_password
# from .models import User  # Import your custom User model


class Store(models.Model):
    name = models.CharField(max_length=100)
    owner_name = models.CharField(max_length=100)
    mobile = models.CharField(max_length=15, unique=True)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)

    address = models.TextField()
    pincode = models.CharField(max_length=10)


    store_license_document = models.FileField(upload_to="documents/licenses/", null=True, blank=True)
    owner_id_proof = models.FileField(upload_to="documents/id_proof/", null=True, blank=True)
    # store_image = models.ImageField(upload_to="documents/store_images/", null=True, blank=True)

    # # ✅ Token for auth
    token = models.CharField(max_length=255, blank=True, null=True, unique=True)
    expo_push_token = models.CharField(max_length=255, blank=True, null=True)  # 👈 Add this


    # # ✅ Trust & status flags
    # is_verified = models.BooleanField(default=False)  # Admin will mark this True after verifying documents
    is_active = models.BooleanField(default=True)

    # created_at = models.DateTimeField(auto_now_add=True)
    created_at = models.DateTimeField(default=timezone.now)
    drug_license_number = models.CharField(max_length=100, default='UNKNOWN')
    gst_number = models.CharField(max_length=100, default='NA')
    store_image = models.ImageField(upload_to='store_images/', blank=True, null=True)
    document = models.FileField(upload_to='store_documents/', blank=True, null=True)
    is_verified = models.BooleanField(default=False)
    latitude = models.FloatField(null=True, blank=True)  # ⭐ Keep for migration
    longitude = models.FloatField(null=True, blank=True) # ⭐ Keep for migration
    location = models.PointField(null=True, blank=True, srid=4326, geography=True, db_index=True) # 🌍 Real-world Geography
    geohash = models.CharField(max_length=12, db_index=True, blank=True, null=True) # 🔑 For O(log N) spatial scaling
    is_online = models.BooleanField(default=False)
    last_seen = models.DateTimeField(default=timezone.now)

    # 📊 Store Performance Tracking (For Elite Ranking)
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=0.0)
    total_ratings = models.IntegerField(default=0)
    avg_response_time_mins = models.IntegerField(default=30) # How fast they quote
    avg_delivery_time_mins = models.IntegerField(default=60) # How fast they deliver
    
    # 🏅 New Performance Metrics
    repeat_order_count = models.IntegerField(default=0)
    completed_orders_count = models.IntegerField(default=0)
    cancelled_orders_count = models.IntegerField(default=0)
    
    # 📈 Conversion Metrics
    quotes_sent_count = models.IntegerField(default=0)
    orders_won_count = models.IntegerField(default=0)
    exposure_count = models.IntegerField(default=0) # How many times shown to users
    
    # 💰 Commercial Stability
    total_completed_value = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    
    quality_score = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)

    @property
    def fulfillment_rate(self):
        total = self.completed_orders_count + self.cancelled_orders_count
        if total == 0: return 100.0
        return round((self.completed_orders_count / total) * 100, 2)

    def get_win_rate(self):
        if self.quotes_sent_count == 0: return 0.0
        return round((self.orders_won_count / self.quotes_sent_count) * 100, 2)

    @property
    def social_proof(self):
        count = self.completed_orders_count
        # Consistent 1-decimal rating
        formatted_rating = round(float(self.average_rating), 1)
        rating_part = f" • {formatted_rating}★ rating" if self.total_ratings >= 5 else ""
        
        if count < 5: return f"New growing pharmacy{rating_part}"
        # Round to nearest 10 or 50 for elite feel
        if count < 50: rounded = (count // 10) * 10
        else: rounded = (count // 50) * 50
        return f"{rounded}+ orders delivered{rating_part}"

    @property
    def is_user(self):
        return False

    @property
    def is_store(self):
        return True

    @property
    def is_authenticated(self):
        return True

    def save(self, *args, **kwargs):
        if self.latitude and self.longitude:
            self.location = Point(float(self.longitude), float(self.latitude), srid=4326)
            self.geohash = geohash.encode(float(self.latitude), float(self.longitude), precision=12)
        if not self.pk:
            self.password = make_password(self.password)
        super().save(*args, **kwargs)

    def check_password(self, raw_password):
        return check_password(raw_password, self.password)

    def __str__(self):
        return self.name


# class Prescription(models.Model):
#     user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='prescriptions', null=True, blank=True)

#     image = models.ImageField(upload_to='prescriptions/')
#     uploaded_at = models.DateTimeField(auto_now_add=True)
#     latitude = models.FloatField(null=True, blank=True)
#     longitude = models.FloatField(null=True, blank=True)
#     # store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name='prescriptions' , null=True, blank=True)
#     def __str__(self):
#         return f"Prescription {self.id}"
class User(models.Model):
    name = models.CharField(max_length=100)
    mobile = models.CharField(max_length=15, unique=True)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)
    address = models.TextField()
    pincode = models.CharField(max_length=10)
    token = models.CharField(max_length=255, blank=True, null=True, unique=True)
    expo_push_token = models.CharField(max_length=255, blank=True, null=True)
    is_online = models.BooleanField(default=False)
    last_seen = models.DateTimeField(default=timezone.now)

    @property
    def is_user(self):
        return True

    @property
    def is_store(self):
        return False

    @property
    def is_authenticated(self):
        return True

    def save(self, *args, **kwargs):
        if not self.pk:
            self.password = make_password(self.password)
        super().save(*args, **kwargs)

    def check_password(self, raw_password):
        return check_password(raw_password, self.password)

    def __str__(self):
        return self.name

class Prescription(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='prescriptions', null=True, blank=True)
    image = models.ImageField(upload_to='prescriptions/')
    uploaded_at = models.DateTimeField(auto_now_add=True, db_index=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    location = models.PointField(null=True, blank=True, srid=4326, geography=True, db_index=True) # 🌍 Real-world Geography
    geohash = models.CharField(max_length=12, db_index=True, blank=True, null=True) # 🔑 High-speed shortlisting
    user_address = models.TextField(null=True, blank=True)  # <-- Add this field
    STATUS_CHOICES = [
          ('normal', 'Normal'),
          ('emergency', 'Emergency'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='normal')
    # store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name='prescriptions' , null=True, blank=True)
    def save(self, *args, **kwargs):
        if self.latitude and self.longitude:
            lat, lon = float(self.latitude), float(self.longitude)
            self.location = Point(lon, lat, srid=4326)
            self.geohash = geohash.encode(lat, lon, precision=12)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Prescription {self.id}"


class PrescriptionResponse(models.Model):
    USER_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('quoted', 'Quoted'),
        ('accepted', 'Accepted'),
        ('processing', 'Processing'),
        ('locked', 'Locked (Ready for Pickup)'),
        ('out_for_delivery', 'Out for Delivery'),
        ('completed', 'Completed'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
        ('dismissed', 'Dismissed'),
        ('expired', 'Expired'),
    ]

    # 🚦 State Machine Definition
    STATUS_TRANSITIONS = {
        'pending': ['quoted', 'accepted', 'dismissed', 'expired'],
        'quoted': ['accepted', 'rejected', 'dismissed', 'expired'],
        'accepted': ['processing', 'cancelled', 'dismissed'],
        'processing': ['locked', 'out_for_delivery', 'cancelled'],
        'locked': ['completed', 'cancelled'],
        'out_for_delivery': ['completed', 'cancelled'],
        'completed': [],
        'cancelled': [],
        'dismissed': [],
        'expired': [],
        'rejected': [],
    }
    # CONTACT_STATUS_CHOICES = [
    #     ('not_contacted', 'Not Contacted'),
    #     ('contacted', 'Contacted'),
    #     ('done', 'Done'),
    # ]

    # Store contact status (e.g., store ne contact kiya ya nahi)
    # store_contact_status = models.CharField(
    #     max_length=20,
    #     choices=CONTACT_STATUS_CHOICES,
    #     default='not_contacted'
    # )

    # User contact status (e.g., user ne pharmacy se contact kiya ya nahi)


    # store_contact_note = models.TextField(null=True, blank=True)
    user_contact_note = models.TextField(null=True, blank=True)
    store_contact_note = models.TextField(null=True, blank=True)  # ✅ Correct place

    user_status = models.CharField(
        max_length=20,
        choices=USER_STATUS_CHOICES,
        default='pending'
    )
    DELIVERY_OPTION_CHOICES = [
        ('walk_in', 'Walk-in'),
        ('online', 'Online Delivery'),
    ]

    delivery_option = models.CharField(
        max_length=20,
        choices=DELIVERY_OPTION_CHOICES,
        null=True,
        blank=True
    )

    total_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    distance_km = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, help_text="Distance from user in kilometers")
    quality_score = models.DecimalField(max_digits=5, decimal_places=2, default=0.0)


    store_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    store_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    store_address = models.TextField(null=True, blank=True)
    prescription = models.ForeignKey('Prescription', on_delete=models.CASCADE, related_name='responses', null=True, blank=True)
    image = models.FileField(upload_to='response_images/', null=True, blank=True)  # New field for image upload
    user = models.ForeignKey(User, on_delete=models.CASCADE)  # The user receiving the response
    response_text = models.TextField(null=True, blank=True)  # 👈 Make it optional

    # New fields for storing store information
    store_name = models.CharField(max_length=255, null=True, blank=True)
    store_contact = models.CharField(max_length=255, null=True, blank=True)
    store = models.ForeignKey('Store', on_delete=models.CASCADE, related_name='responses', null=True, blank=True)  # Store reference

    # 🛡️ Stock Verification Safeguards
    stock_verified_at = models.DateTimeField(null=True, blank=True)


    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    # 🔒 Level 5 Bulletproof Architecture Fields
    is_locked = models.BooleanField(default=False)
    is_unresponsive = models.BooleanField(default=False)
    response_version = models.IntegerField(default=1)
    last_refresh_requested_at = models.DateTimeField(null=True, blank=True)

    # 🚦 Cancel Flow — Zomato-style state tracking
    is_processing_started = models.BooleanField(default=False)  # Store: bill generation started
    is_packed = models.BooleanField(default=False)               # Store: medicine ready/packed
    
    # 🏁 Cancellation Data Persistence
    cancelled_by = models.CharField(max_length=10, choices=[('user', 'User'), ('store', 'Store'), ('system', 'System')], null=True, blank=True)
    cancel_reason = models.TextField(null=True, blank=True)
    
    # 🛒 Quotation Strategy Options
    QUOTATION_SCENARIO_CHOICES = [
        ('exact_brand', 'All Required Brands Available'),
        ('all_generic', 'All Generics Available'),
        ('mixed', 'Mixed (Brand + Generic)'),
        ('substitutes', 'Alternative Brands / Substitutes'),
        ('partial', 'Partially Available')
    ]
    quotation_scenario = models.CharField(
        max_length=20, choices=QUOTATION_SCENARIO_CHOICES, null=True, blank=True
    )

    accepted_at = models.DateTimeField(null=True, blank=True)    # For 5-min grace period
    processing_at = models.DateTimeField(null=True, blank=True)
    locked_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        # 🛡️ Layer 1: Atomic Integrity & Transition Validation
        status_changed = False
        old_status = None
        new_status = self.user_status
        user_context = kwargs.pop('user_context', None) # Custom arg to track who changed it

        if self.pk:
            original = PrescriptionResponse.objects.get(pk=self.pk)
            old_status = original.user_status
            
            # ✅ TERMINAL STATE PROTECTION
            if old_status in ['completed', 'cancelled', 'expired', 'dismissed']:
                # Allow updating internal flags but not status once terminal
                if old_status != new_status:
                    from django.core.exceptions import ValidationError
                    raise ValidationError(f"Cannot change status from terminal state '{old_status}'.")

            # ✅ TRANSITION VALIDATION
            if old_status != new_status:
                allowed = self.STATUS_TRANSITIONS.get(old_status, [])
                if new_status not in allowed:
                    from django.core.exceptions import ValidationError
                    raise ValidationError(
                        f"Illegal status jump from {old_status} to {new_status}."
                    )
                status_changed = True

            # ✅ CANCEL REASON ENFORCEMENT
            if new_status == 'cancelled' and not self.cancel_reason:
                from django.core.exceptions import ValidationError
                raise ValidationError("Cancellation reason is mandatory.")

            # ✅ PRICE LOCK ENFORCEMENT
            if original.is_locked:
                if self.total_amount != original.total_amount:
                     from django.core.exceptions import ValidationError
                     raise ValidationError("Locked order: Cannot modify pricing.")

            # Auto-increment version on every update
            self.response_version += 1

        # Auto-set timestamps for key states
        now = timezone.now()
        if self.user_status == 'accepted' and not self.accepted_at:
            self.accepted_at = now
        
        if self.user_status == 'processing' and not self.processing_at:
            self.processing_at = now

        if self.user_status in ['locked', 'out_for_delivery'] and not self.locked_at:
            self.locked_at = now
            self.is_locked = True

        if self.user_status == 'completed' and not self.completed_at:
            self.completed_at = now

        super().save(*args, **kwargs)

        # 📜 LOG STATUS HISTORY
        if status_changed and old_status:
            PrescriptionResponseStatusHistory.objects.create(
                response=self,
                from_status=old_status,
                to_status=new_status,
                reason=self.cancel_reason if new_status == 'cancelled' else None,
                changed_by_name=str(user_context) if user_context else "system"
            )

    @property
    def is_ratable(self):
        from django.utils import timezone
        import datetime
        # Only completed or cancelled orders can be rated
        if self.user_status not in ['completed', 'cancelled']:
            return False
        
        # Rating window: 48 hours from the last update (when it was completed/cancelled)
        current_time = timezone.now()
        if current_time - self.updated_at > datetime.timedelta(hours=48):
            return False
        
        return True


# models.py

class ReportNote(models.Model):
    response = models.ForeignKey('PrescriptionResponse', on_delete=models.CASCADE, related_name='reports')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user} - {self.response.id} - {self.created_at}"
class StoreReportNote(models.Model):
    response = models.ForeignKey('PrescriptionResponse', on_delete=models.CASCADE, related_name='store_reports')
    store = models.ForeignKey('Store', on_delete=models.CASCADE)
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.store.name} - {self.note[:20]}"

class PrescriptionResponseStatusHistory(models.Model):
    """
    Elite Audit Trail: Tracks every status transition for a response.
    Essential for 'Strict FSM' and debugging production state issues.
    """
    response    = models.ForeignKey('PrescriptionResponse', on_delete=models.CASCADE, related_name='status_history')
    from_status = models.CharField(max_length=20, choices=PrescriptionResponse.USER_STATUS_CHOICES)
    to_status   = models.CharField(max_length=20, choices=PrescriptionResponse.USER_STATUS_CHOICES)
    reason      = models.TextField(null=True, blank=True)
    changed_by_name = models.CharField(max_length=100, null=True, blank=True)
    created_at  = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Order {self.response_id}: {self.from_status} -> {self.to_status} at {self.created_at}"

class PrescriptionTargetStore(models.Model):
    prescription = models.ForeignKey(Prescription, on_delete=models.CASCADE, related_name='target_stores')
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name='target_prescriptions')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Prescription {self.prescription.id} sent to Store {self.store.id}"

class PrescriptionResponseMedicine(models.Model):
    response = models.ForeignKey(PrescriptionResponse, on_delete=models.CASCADE, related_name='medicines')
    medicine_name = models.CharField(max_length=255)
    
    MEDICINE_TYPE_CHOICES = [
        ('brand', 'Original Brand'),
        ('generic', 'Generic Equivalent'),
        ('substitute', 'Different Brand / Substitute')
    ]
    medicine_type = models.CharField(max_length=20, choices=MEDICINE_TYPE_CHOICES, default='brand')
    
    price = models.DecimalField(max_digits=10, decimal_places=2)
    medicine_brand = models.CharField(max_length=255, null=True, blank=True)
    is_available = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.medicine_name} - {self.price}"

class ChatThread(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="chat_threads")
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="chat_threads")
    prescription = models.ForeignKey(Prescription, on_delete=models.SET_NULL, null=True, blank=True, related_name="chat_threads")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)
    
    class Meta:
        unique_together = ('user', 'store', 'prescription')

    def __str__(self):
        return f"Chat between {self.user.name} and {self.store.name}"

class ChatMessage(models.Model):
    SENDER_CHOICES = [
        ('user', 'User'),
        ('store', 'Store')
    ]
    
    thread = models.ForeignKey(ChatThread, on_delete=models.CASCADE, related_name="messages")
    sender_type = models.CharField(max_length=10, choices=SENDER_CHOICES, db_index=True)
    text = models.TextField(null=True, blank=True)
    audio = models.FileField(upload_to='chat_audio/', null=True, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    is_edited = models.BooleanField(default=False)
    is_deleted_for_everyone = models.BooleanField(default=False)
    deleted_by_user = models.BooleanField(default=False)
    deleted_by_store = models.BooleanField(default=False)
    image = models.ImageField(upload_to='chat_images/', null=True, blank=True)
    video = models.FileField(upload_to='chat_videos/', null=True, blank=True)
    reply_to = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='replies')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        if self.audio:
            return f"{self.sender_type}: [Audio Message]"
        return f"{self.sender_type}: {self.text[:20] if self.text else ''}"

class Rating(models.Model):
    GIVER_CHOICES = [
        ('user', 'User'),
        ('store', 'Store'),
    ]
    TARGET_CHOICES = [
        ('user', 'User'),
        ('store', 'Store'),
    ]
    
    order = models.ForeignKey(PrescriptionResponse, on_delete=models.CASCADE, related_name='ratings')
    given_by = models.CharField(max_length=10, choices=GIVER_CHOICES)
    target_type = models.CharField(max_length=10, choices=TARGET_CHOICES) # Who is receiving the rating
    rating = models.PositiveSmallIntegerField() # 1-5
    review = models.TextField(null=True, blank=True)
    tags = models.JSONField(default=list, blank=True)
    is_edited = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('order', 'given_by')

    def __str__(self):
        return f"Rating for Order {self.order.id} by {self.given_by} ({self.rating} stars)"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 📋 WS EVENT AUDIT LOG — Elite Reliability Layer
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
class WSEventLog(models.Model):
    """
    Lightweight audit trail for every WebSocket fulfillment broadcast.
    Used for:
      - Idempotency verification (event_id uniqueness)
      - Silent failure detection (query for un-acked events)
      - Debugging production issues without log files
    """
    event_id    = models.CharField(max_length=36, unique=True, db_index=True)
    event_type  = models.CharField(max_length=50)   # e.g. 'new_offer', 'status_change'
    user_id     = models.IntegerField(db_index=True)
    response_id = models.IntegerField(null=True, blank=True, db_index=True)
    payload     = models.JSONField(default=dict)
    created_at  = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user_id', 'created_at']),
        ]

    def __str__(self):
        return f"[{self.event_type}] event={self.event_id[:8]}… user={self.user_id}"
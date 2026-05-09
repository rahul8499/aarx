from django.db.models.signals import post_save
from django.dispatch import receiver
import logging
from django.utils import timezone
from decimal import Decimal
from django.db.models import F, Avg
from .models import Prescription, PrescriptionResponse, PrescriptionTargetStore, Rating, Store

logger = logging.getLogger(__name__)

# 1. Prescription uploaded → notify all nearby stores
@receiver(post_save, sender=Prescription)
def on_prescription_saved(sender, instance, created, **kwargs):
    if not created: return
    try:
        from .tasks import notify_nearby_stores_task
        notify_nearby_stores_task.delay(instance.id)
    except Exception as e: logger.error(f"Failed to queue nearby stores task: {e}")

# 2. Store sends response → notify user & update conversion metrics
@receiver(post_save, sender=PrescriptionResponse)
def on_prescription_response_saved(sender, instance, created, **kwargs):
    if created and instance.store:
        Store.objects.filter(id=instance.store.id).update(quotes_sent_count=F('quotes_sent_count') + 1)
        
    if not created: return
    
    user = instance.user
    if user and user.expo_push_token:
        try:
            from .tasks import notify_user_response_task
            notify_user_response_task.delay(user.id, instance.prescription_id, instance.id, instance.store.name)
        except Exception as e: logger.error(f"Failed to queue user notification: {e}")

# 3. Performance tracking on status change
@receiver(post_save, sender=PrescriptionResponse)
def on_response_status_performance_update(sender, instance, created, **kwargs):
    if created or not instance.store: return

    store_id = instance.store.id

    if instance.user_status == 'accepted':
        Store.objects.filter(id=store_id).update(orders_won_count=F('orders_won_count') + 1)

    elif instance.user_status == 'completed':
        # Update simple metrics via atomic update
        Store.objects.filter(id=store_id).update(
            completed_orders_count=F('completed_orders_count') + 1,
            total_completed_value=F('total_completed_value') + (instance.total_amount or 0)
        )
        
        # Calculate delivery time metrics (requires reload)
        store = Store.objects.get(id=store_id)
        if instance.accepted_at and instance.completed_at:
            duration = (instance.completed_at - instance.accepted_at).total_seconds() / 60
            current_avg = float(store.avg_delivery_time_mins or 60)
            new_avg = (current_avg * 0.8) + (duration * 0.2)
            store.avg_delivery_time_mins = int(new_avg)
            
        # Repeat customer logic
        is_repeat = PrescriptionResponse.objects.filter(
            user=instance.user, store=store, user_status='completed'
        ).exclude(id=instance.id).exists()
        if is_repeat:
            store.repeat_order_count = F('repeat_order_count') + 1
        
        store.save()

    elif instance.user_status == 'cancelled' and instance.cancelled_by == 'store':
        Store.objects.filter(id=store_id).update(cancelled_orders_count=F('cancelled_orders_count') + 1)
        if instance.accepted_at:
            Store.objects.filter(id=store_id).update(quality_score=F('quality_score') - Decimal('10.0'))

# 4. Rating Saved → Update Analytics
@receiver(post_save, sender=Rating)
def on_rating_saved(sender, instance, created, **kwargs):
    if instance.target_type == 'store' and instance.order and instance.order.store:
        store = instance.order.store
        ratings = Rating.objects.filter(target_type='store', order__store=store)
        
        # Calculate new average and total safely
        agg = ratings.aggregate(avg=Avg('rating'))
        store.average_rating = agg['avg'] or 0.0
        store.total_ratings = ratings.count()
        store.save()
        logger.info(f"Updated rating for store {store.id}: {store.average_rating}")

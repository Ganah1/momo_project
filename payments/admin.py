from django.contrib import admin
from .models import Payment

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('email', 'amount', 'reference', 'status', 'channel', 'created_at' ,)
    list_filter = ('status', 'channel', 'created_at')
    search_fields = ('email', 'reference')
    readonly_fields = ('email', 'amount', 'reference', 'status', 'channel', 'created_at', 'updated_at')
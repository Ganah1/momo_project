from django.urls import path
from . import views

urlpatterns = [
    path('', views.payments_page, name='payments_page'),
    path('initialize/', views.initialize_payment, name='initialize_payment'),
    path('callback/', views.payment_callback, name='payment_callback'),
    path('webhook/', views.paystack_webhook, name='paystack_webhook'),
]
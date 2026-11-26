import hashlib
import hmac
import json
import uuid
import requests
from decimal import Decimal
from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, HttpResponseBadRequest
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .models import Payment

PAYSTACK_URL = 'https://api.paystack.co'

def payments_page(request):
    return render(request, 'payments.html')

@require_POST
def initialize_payment(request):
    email = request.POST.get('email', '').strip()
    if not email:
        return render(request, 'payments.html', {'error': 'Please enter your email address.'})

    amount_in_pesewas = 1000 
    reference = str(uuid.uuid4())

    # 1. Save pending payment to PostgreSQL database
    Payment.objects.create(
        email=email,
        amount=Decimal('10.00'),
        reference=reference,
        status='pending'
    )

    # CRITICAL FIX: .strip() removes any hidden spaces or newlines from the .env file
    secret_key = settings.PAYSTACK_SECRET_KEY.strip()
    
    print("=== DJANGO KEY CHECK ===")
    print("Exact key being sent:", repr(secret_key))
    print("========================")

    # 2. Initialize transaction with Paystack
    headers = {
        'Authorization': f'Bearer {secret_key}',
        'Content-Type': 'application/json'
    }
    data = {
        'email': email,
        'amount': amount_in_pesewas,
        'reference': reference,
        'callback_url': f"{settings.SITE_URL.strip()}/callback/",
        'channels': ['mobile_money']
    }

    try:
        response = requests.post(f"{PAYSTACK_URL}/transaction/initialize", headers=headers, json=data)
        response_data = response.json()
        
        if response_data.get('status'):
            return redirect(response_data['data']['authorization_url'])
        else:
            return render(request, 'payments.html', {'error': f"Paystack Error: {response_data.get('message', 'Unknown')}"})
    except Exception as e:
        return render(request, 'payments.html', {'error': f'Server error: {str(e)}'})

def payment_callback(request):
    reference = request.GET.get('reference')
    if not reference:
        return render(request, 'payments.html', {'error': 'No reference provided.'})

    payment = get_object_or_404(Payment, reference=reference)

    secret_key = settings.PAYSTACK_SECRET_KEY.strip()
    headers = {'Authorization': f'Bearer {secret_key}'}
    
    try:
        response = requests.get(f"{PAYSTACK_URL}/transaction/verify/{reference}", headers=headers)
        response_data = response.json()

        if response_data.get('status') and response_data['data']['status'] == 'success':
            payment.status = 'success'
            payment.channel = response_data['data'].get('channel', 'mobile_money')
            payment.save()
            return render(request, 'payments.html', {'payment': payment})
        else:
            payment.status = 'failed'
            payment.save()
            return render(request, 'payments.html', {'payment': payment})
    except Exception:
        return render(request, 'payments.html', {'error': 'Could not verify payment at this time.'})

@csrf_exempt
@require_POST
def paystack_webhook(request):
    paystack_signature = request.META.get('HTTP_X_PAYSTACK_SIGNATURE')
    if not paystack_signature:
        return HttpResponseBadRequest("No signature provided")

    body = request.body
    webhook_secret = settings.PAYSTACK_WEBHOOK_SECRET.strip()
    
    expected_signature = hmac.new(
        webhook_secret.encode('utf-8'),
        body,
        hashlib.sha512
    ).hexdigest()

    if not hmac.compare_digest(expected_signature, paystack_signature):
        return HttpResponseBadRequest("Invalid signature")

    try:
        event = json.loads(body)
    except json.JSONDecodeError:
        return HttpResponseBadRequest("Invalid JSON")

    if event.get('event') == 'charge.success':
        data = event.get('data', {})
        reference = data.get('reference')
        
        try:
            payment = Payment.objects.get(reference=reference)
            if payment.status != 'success':
                payment.status = 'success'
                payment.channel = data.get('channel', 'mobile_money')
                payment.save()
        except Payment.DoesNotExist:
            pass

    return HttpResponse("Webhook received", status=200)
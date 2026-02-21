import re
import json
from datetime import timedelta, datetime, date

from django.conf import settings
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse, Http404

from rest_framework.decorators import api_view, parser_classes, permission_classes, authentication_classes
from rest_framework.parsers import JSONParser, FormParser
from rest_framework.response import Response
from rest_framework import status

from .models import User, OTP, DonorProfile, CharityProfile, AccountDeleteRequest, PasswordOTP, PasswordResetOTP, AuditTrail, AccountDeleteRequest2, PasswordHistory2,PasswordLock2,PasswordOTP2, ProfileHistory
from .models import CharityBlogCategoryType, CharityBlogType, CharityBlog, CharityBlogLike, CharityBlogReport, CharityBlogAdditionalImage, CharityBlogShare, DonorBlog, DonorBlogReport,DonorBlogCategoryType, DonorBlogAdditionalImage, DonorBlogLike, DonorBlogShare, DonorBlogType, charity_default_blog_master_data, donor_default_blog_master_data, DonorStory, DonorStoryLike,DonorStoryReport,DonorStoryShare, CharityStory, CharityStoryLike, CharityStoryReport, CharityStoryShare, LokarthStory, LokarthStoryAuditLog
from .utils import generate_otp, send_otp_sms, generate_jwt, get_user_from_token, send_notification_sms, create_password_reset_otp, notify_password_changed, validate_password_rules, get_object_or_404, validate_blog_action, validate_story_content, validate_Charitystory_content, require_admin
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.pagination import PageNumberPagination
from .serializers import DonorProfileSerializer, CharityBlogDetailSerializer, CharityBlogListSerializer, DonorBlogDetailSerializer, DonorBlogListSerializer
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from django.contrib.auth.hashers import make_password, check_password
import random
from django.db.models import Q, F
from django.db import transaction, connection

from .models import (
    CharityProfile,
    CharityAddress,
    CharityPreference,
    ActivityLog,
    ProfileHistory
)
from .utils import generate_charity_id
from ui import models



from PIL import Image
MAX_IMAGE_SIZE = 5 * 1024 * 1024 


MAX_RESENDS = 5  # max OTP resend per attempt
OTP_VALIDITY_MINUTES = 30
MAX_OTP_ATTEMPTS = 5
LOCK_HOURS = 24
MIN_PASSWORD_LENGTH = 12
STATIC_OTP = "1234"
OTP_EXPIRY_MINUTES = 10


@api_view(["GET"])
def onboarding_1(request):
    return Response({
        "status": status.HTTP_200_OK,
        "message": "Onboarding screen 1",
        "data": {
            "screen": 1,
            "title": "Donate with Purpose",
            "subtitle": "One Platform, Limitless Impact",
            "description": "Lokarth connects you to those who need it most. All in one place.",
            "image": "https://your-cdn.com/onboarding/1.png",
            "show_skip": True,
            "show_next": True
        }
    })


@api_view(["GET"])
def onboarding_2(request):
    return Response({
        "status": status.HTTP_200_OK,
        "message": "Onboarding screen 2",
        "data": {
            "screen": 2,
            "title": "In a world of doubt, trust matters",
            "subtitle": "Transparency you can rely on",
            "description": "Lokarth ensures your contributions reach the right hands, every time.",
            "image": "https://your-cdn.com/onboarding/2.png",
            "show_skip": True,
            "show_next": True
        }
    })


@api_view(["GET"])
def onboarding_3(request):
    return Response({
        "status": status.HTTP_200_OK,
        "message": "Onboarding screen 3",
        "data": {
            "screen": 3,
            "title": "Let’s rebuild kindness",
            "subtitle": "Start your giving journey with Lokarth",
            "description": "Join thousands creating real change together.",
            "image": "https://your-cdn.com/onboarding/3.png",
            "show_skip": False,
            "show_next": False,
            "show_get_started": True
        }
    })


    
@api_view(["GET"])
def global_donor_dropdowns(request):
    # Build dropdowns with numeric ids and camelCase keys
    donor_types = [
        {"id": idx + 1, "name": label}
        for idx, (key, label) in enumerate(DonorProfile.DONOR_TYPE_CHOICES)
    ]

    donation_frequencies = [
        {"id": idx + 1, "name": label}  
        for idx, (key, label) in enumerate(DonorProfile.DONATION_FREQUENCY_CHOICES)
    ]

    # Donation categories come from DB and already have numeric ids
    donation_categories = [
        {"id": idx + 1, "name": label} 
        for idx, (key, label) in enumerate(DonorProfile.CATEGORY_CHOICES)
    ]

    # Report reasons: enumerate and return numeric ids
    donor_blog_report_reasons = [
        {"id": idx + 1, "name": label}
        for idx, (key, label) in enumerate(DonorBlogReport.REASON_CHOICES)
    ]

    charity_blog_report_reasons = [
        {"id": idx + 1, "name": label}
        for idx, (key, label) in enumerate(CharityBlogReport.REASON_CHOICES)
    ]

    data = {
        "donor_types": donor_types,
        "donation_frequencies": donation_frequencies,
        "donation_categories": donation_categories,
        "donor_blog_report_reasons": donor_blog_report_reasons,
        "charity_blog_report_reasons": charity_blog_report_reasons,
    }

    return Response({
        "status": 200,
        "message": "Dropdown data fetched successfully",
        "data": data
    })


@api_view(["GET"])
def roles_list(request):
    """Return available roles with numeric ids, title and an empty message placeholder."""
    data = []
    for rid, meta in User.ROLE_MAP.items():
        role_name = (meta.get("role") or "").capitalize()
        data.append({
            "id": int(rid),
            "title": meta.get("title") or meta.get("role"),
            "message": f"{role_name} profile is selected successfully"
        })

    return Response({"status": 200, "message": "Roles fetched successfully", "data": data})

@api_view(["POST"])
@parser_classes([JSONParser, FormParser])
def global_send_otp(request):
    # Normalize incoming data; support JSON, form-data, and raw/text bodies
    data = request.data
    if not isinstance(data, dict):
        try:
            raw = request.body.decode("utf-8") if isinstance(request.body, (bytes, bytearray)) else str(request.body)
            data = json.loads(raw) if raw else {}
        except Exception:
            try:
                data = json.loads(data)
            except Exception:
                data = {}

    # Accept multiple naming conventions for backward compatibility
    otp_for = data.get("otpFor") or data.get("otp_for") or data.get("otpfor")
    mobile_email = data.get("mobileEmail") or data.get("mobile_email") or data.get("mobile")
    flag = data.get("flag")
    otp_type = data.get("type") or data.get("otp_type") or data.get("otpType")

    if not otp_for or not mobile_email or not flag or not otp_type:
        return Response({"error": "otpFor, mobileEmail, flag and type are required"}, status=400)

    # -------------------------
    # Normalize inputs
    # -------------------------
    medium = flag.lower()

    if medium == "mobile":
        mobile = mobile_email
    elif medium == "email":
        return Response({"error": "Email OTP not supported yet"}, status=400)
    else:
        return Response({"error": "Invalid flag. Use mobile or email"}, status=400)

    # -------------------------
    # Validate OTP flow
    # -------------------------
    otp_flow = OTP.objects.filter(type=otp_type).first()
    if not otp_flow:
        return Response({"error": "Invalid OTP type"}, status=400)

    # -------------------------
    # Get user (if exists)
    # -------------------------
    user = User.objects.filter(mobile=mobile).first()

    # =========================
    # 1️⃣ SIGNUP
    # =========================
    if otp_type == "signup":
        if user and user.is_active and not user.is_deleted:
            return Response({
                "status": 200,
                "title": otp_flow.title,
                "message": "User already exists"
            })

        user, _ = User.objects.get_or_create(
            mobile=mobile,
            defaults={
                "is_active": False,
                "is_verified": False,
                "is_deleted": False,
                "onboarding_step": "role",
            }
        )

        if user.is_deleted:
            user.is_deleted = False
            user.deleted_at = None
            user.is_active = False
            user.save()

    # =========================
    # 2️⃣ SIGNIN
    # =========================
    elif otp_type == "signin":
        if not user:
            return Response({"error": "User not found"}, status=404)
        if user.is_deleted:
            return Response({"error": "Account deleted. Please signup again."}, status=403)

    # =========================
    # 3️⃣ FORGOT PASSWORD
    # =========================
    elif otp_type == "forgot_password":
        if not user:
            return Response({"error": "User not found"}, status=404)

    # =========================
    # 4️⃣ UPDATE PASSWORD
    # =========================
    elif otp_type == "update_password":
        user = get_user_from_token(request)
        if not user:
            return Response({"error": "Unauthorized"}, status=401)
        mobile = user.mobile

    # =========================
    # CREATE OTP
    # =========================
    OTP.objects.filter(
        mobile=mobile,
        type=otp_type,
        is_used=False
    ).update(is_used=True)

    OTP.objects.create(
        mobile=mobile,
        otp=STATIC_OTP,
        type=otp_type,
        expires_at=timezone.now() + timedelta(minutes=OTP_EXPIRY_MINUTES)
    )

    # -------------------------
    # Response (CRM driven)
    # -------------------------
    defaults = OTP.get_otp_response(otp_type)

    return Response({
        "status": status.HTTP_200_OK,
        "otpFor": otp_for,
        "title": otp_flow.title or defaults["title"],
        "message": otp_flow.message or defaults["message"]
    })



@api_view(["POST"])
@parser_classes([JSONParser, FormParser])
def global_verify_otp(request):
    mobile = request.data.get("mobile")
    # Accept either `otp` or `otp_input` from clients for backward compatibility
    otp_input = request.data.get("otp") or request.data.get("otp_input")
    otp_type = request.data.get("type")
    medium = request.data.get("medium")  # only needed for update password

    if not mobile or not otp_input or not otp_type:
        return Response({"error": "Mobile, OTP and type are required"}, status=400)

    # 1️⃣ Fetch OTP object
    try:
        otp_obj = OTP.objects.get(
            mobile=mobile,
            otp=STATIC_OTP,  # STATIC OTP check
            type=otp_type,
            is_used=False
        )
    except OTP.DoesNotExist:
        return Response({"error": "Invalid OTP"}, status=400)

    # 2️⃣ Check expiry
    if otp_obj.is_expired():
        return Response({"error": "OTP expired"}, status=400)

    # 3️⃣ Mark OTP as used
    otp_obj.is_used = True
    otp_obj.verified_at = timezone.now()
    otp_obj.save()

    # 4️⃣ Fetch user (if exists)
    user = User.objects.filter(mobile=mobile).first()

    # =========================
    # FLOW ACTIONS
    # =========================
    next_step = None
    token = None

    if otp_type == "signup":
        if not user:
            user = User.objects.create(
                mobile=mobile,
                is_active=True,
                is_verified=True,
                is_deleted=False,
                onboarding_step="role"
            )
        else:
            user.is_active = True
            user.is_verified = True
            user.is_deleted = False
            user.onboarding_step = "role"
            user.save()

        token = generate_jwt(user)
        next_step = "select_role"

    elif otp_type == "signin":
        if not user:
            return Response({"error": "User not found"}, status=404)
        if user.is_deleted:
            return Response({"error": "Account deleted. Please signup again."}, status=403)

        user.is_verified = True
        user.save()
        token = generate_jwt(user)
        next_step = "select_role"

    elif otp_type == "forgot":
        if not user:
            return Response({"error": "User not found"}, status=404)
        next_step = "reset_password"

    elif otp_type == "update":
        user = get_user_from_token(request)
        if not user:
            return Response({"error": "Unauthorized"}, status=401)

        if medium == "mobile" and not user.mobile:
            return Response({"error": "Mobile not registered"}, status=400)
        if medium == "email" and not user.email:
            return Response({"error": "Email not registered"}, status=400)

        next_step = "update_password"

    # 5️⃣ Get dynamic title/message from OTP flow
    otp_flow_meta = OTP.objects.filter(type=otp_type).first()
    defaults = OTP.get_otp_response(otp_type)
    if otp_flow_meta:
        title = otp_flow_meta.title or defaults.get("title") or (otp_type.capitalize() + " OTP")
        message = otp_flow_meta.message or defaults.get("message") or "OTP verified"
    else:
        title = defaults.get("title") or (otp_type.capitalize() + " OTP")
        message = defaults.get("message") or "OTP verified"

    # 6️⃣ Return response (include type/title and use flow-specific success message)
    resp = {
        "status": status.HTTP_200_OK,
        "type": otp_type,
        "message": message,
    }
    if token:
        resp["token"] = token
    if next_step:
        resp["next_step"] = next_step

    # Override message with flow-specific success text
    verify_success_map = {
        "signup": "Signup successful",
        "signin": "Signin successful",
        "forgot_password": "Forgot password verified",
        "update_password": "Password update successful",
    }
    resp["message"] = verify_success_map.get(otp_type, resp["message"]) or resp["message"]

    return Response(resp, status=200)


""" # =====================
# SIGNUP - SEND OTP
# =====================
# @api_view(["POST"])
# @parser_classes([JSONParser])
# def signup(request):
#     mobile = request.data.get("mobile")

#     if not mobile:
#         return Response({"error": "Mobile required"}, status=400)
#     # If an active user already exists, short-circuit
#     existing_active = User.objects.filter(mobile=mobile, is_deleted=False, is_active=True).first()
#     if existing_active:
#         return Response({"message": "User already exists"}, status=200)

#     # Ensure a user record exists so signin/find works even before OTP verification.
#     # This will create a pending user or reactivate a soft-deleted record into pending state.
#     user, created = User.objects.get_or_create(
#         mobile=mobile,
#         defaults={
#             "is_verified": False,
#             "is_active": False,
#             "is_deleted": False,
#             "onboarding_step": "role",
#         },
#     )

#     if not created and user.is_deleted:
#         user.is_deleted = False
#         user.is_active = False
#         user.deleted_at = None
#         user.save()

#     # Generate OTP for signup/verification
#     otp = generate_otp()

#     OTP.objects.create(
#         mobile=mobile,
#         otp=otp,
#         expires_at=timezone.now() + timedelta(minutes=10),
#         is_used=False
#     )

#     send_otp_sms(mobile, otp)

#     return Response({"message": "OTP sent successfully"}, status=200)


# # =====================
# # VERIFY OTP + JWT
# # =====================
# @api_view(["POST"])
# @parser_classes([JSONParser])
# def verify_otp(request):
#     mobile = request.data.get("mobile")
#     otp_input = request.data.get("otp")

#     if not mobile or not otp_input:
#         return Response({"error": "Mobile and OTP required"}, status=400)

#     otp_obj = OTP.objects.filter(
#         mobile=mobile,
#         otp=otp_input,
#         is_used=False,
#         expires_at__gte=timezone.now()
#     ).first()

#     if not otp_obj:
#         return Response({"error": "Invalid or expired OTP"}, status=400)

#     otp_obj.is_used = True
#     otp_obj.save()
#     otp_obj.delete()

#     # 🔥 IMPORTANT PART
#     user = User.objects.filter(mobile=mobile).first()

#     if user:
#         # User exists (active or deleted)
#         user.is_deleted = False
#         user.is_active = True
#         user.is_verified = True
#         user.onboarding_step = "role"
#         user.deleted_at = None
#         user.save()
#     else:
#         # New user
#         user = User.objects.create(
#             mobile=mobile,
#             is_verified=True,
#             onboarding_step="role",
#             is_deleted=False,
#             is_active=True
#         )

#     token = generate_jwt(user)

#     return Response({
#         "message": "OTP verified",
#         "token": token,
#         "next_step": "select_role"
#     }, status=200)
"""


# =====================
# SELECT ROLE (JWT)
# =====================

@api_view(["POST"])
def select_role(request):
    # Allow role selection with JWT or by providing `mobile` when token is not present.
    user = get_user_from_token(request)  # try JWT first

    if not user:
        mobile = request.data.get("mobile")
        if not mobile:
            return Response({"error": "Unauthorized: token or mobile is required"}, status=401)
        user = User.objects.filter(mobile=mobile).first()
        if not user:
            return Response({"error": "User not found for provided mobile"}, status=404)

    role_id = request.data.get("role_id")  # 1=donor, 2=charity, 3=campaign
    if not role_id:
        return Response({"error": "role_id is required"}, status=400)

    try:
        role_id = int(role_id)
    except ValueError:
        return Response({"error": "Invalid role_id"}, status=400)

    # Get role details from model's ROLE_MAP
    role_details = User.get_role_details(role_id)
    if not role_details:
        return Response({"error": "Invalid role_id"}, status=400)

    # Update user
    user.role = role_details["role"]
    user.onboarding_step = f"{user.role}_profile"
    user.save()

    # Respond dynamically (do not return a token here)
    return Response({
        "role": user.role,
        "title": role_details["title"],
        "subtitle": role_details["subtitle"]
    }, status=200)




# =====================
# DONOR ONBOARDING
# =====================
@api_view(["POST"])
@parser_classes([JSONParser])
def donor_onboarding(request):
    user = get_user_from_token(request)
    if not user or user.role != "donor":
        return Response({"error": "Unauthorized"}, status=401)
    
    first_name = request.data.get("first_name")
    if not first_name or len(first_name) < 3 or len(first_name) > 50:
        return Response(
            {"error": "Please enter a valid first name (3–50 characters)."},
            status=400
        )
    email = request.data.get("email")
    if email:
        email_regex = r"^[\w\.-]+@[\w\.-]+\.\w+$"
        if not re.fullmatch(email_regex, email):
            return Response(
                {"email": "Enter a valid email address."},
                status=400
            )
    categories = request.data.get("categories")

    # Derive allowed category keys from model choices to keep single source of truth
    CATEGORY_CHOICES = [k for k, _ in DonorProfile.CATEGORY_CHOICES]
    if not categories or not isinstance(categories, list) or len(categories) == 0:
        return Response({"categories": "Select at least one category."}, status=400)
    invalid_categories = [c for c in categories if c not in CATEGORY_CHOICES]
    if invalid_categories:
        return Response({"categories": f"Invalid category: {invalid_categories[0]}"}, status=400)

    pincode = request.data.get("pincode")
    if not pincode or not isinstance(pincode, str) or (not pincode.isdigit()) or len(pincode) != 6:
        return Response({"error": "Enter a valid 6-digit pincode."}, status=400)

    pan = request.data.get("pan")
    if pan:
        pan = pan.strip().upper()
        pan_pattern = r"^[A-Z]{5}[0-9]{4}[A-Z]{1}$"
        if not re.match(pan_pattern, pan):
            return Response({"error": "Invalid PAN format."}, status=400)
        
    # categories_str = ",".join(categories)
    if not all([first_name,email,categories, pincode,pan]):
        return Response({"error": "All required fields must be filled"}, status=status.HTTP_400_BAD_REQUEST)

   

    
    try:
        with transaction.atomic():
            # deactivate any old profiles (history)
            DonorProfile.objects.filter(
                user=user,
                is_active=True
            ).update(
                is_active=False,
                status="inactive"
            )

            # create fresh active profile
            profile = DonorProfile.objects.create(
                user=user,
                first_name=first_name,
                email=email,
                pincode=pincode,
                pan=pan,
                status="active",
                is_active=True,
                is_editable=False,
                # leave JSONField default for categories; we'll assign below
            )

            # Persist categories into the JSONField (store as list of strings)
            try:
                profile.categories = categories
                profile.save()
            except Exception:
                # Fallback: ensure at least basic save happens
                profile.save()

            # Mark donor profile as verified once donor_id has been generated
            try:
                profile.is_verified = True
                profile.account_status = "verified"
                profile.status = "active"
                profile.is_active = True
                profile.save()
            except Exception:
                pass
            
            user.onboarding_step = "completed"
            user.save()

        return Response({
            "status": status.HTTP_200_OK,
            "message": "Donor Onboarding completed",
            "donor_id": profile.donor_id
        }, status=200)

    except Exception as e:
        return Response({"error": f"Onboarding failed: {str(e)}"}, status=500)
    
"""#=====================
# SIGNIN - SEND OTP
# =====================
# @api_view(["POST"])
# @parser_classes([JSONParser])
# def signin(request):
#     mobile = request.data.get("mobile")

#     if not mobile:
#         return Response({"error": "Mobile number is required"}, status=400)

#     # Get the user
#     user = User.objects.filter(mobile=mobile).first()

#     # User does not exist at all
#     if not user:
#         return Response({"error": "User not found"}, status=404)

#     # If user was soft-deleted, ask them to sign up again (will reactivate on signup)
#     if user.is_deleted:
#         return Response(
#             {"error": "Account deleted. Please sign up again."},
#             status=403
#         )

#     # Allow sending signin OTP even if user is not yet active/verified (signup may have created pending user)

#     #  Generate OTP
#     otp = generate_otp()

#     OTP.objects.create(
#         mobile=mobile,
#         otp=otp,
#         expires_at=timezone.now() + timedelta(minutes=10),
#         is_used=False
#     )

#     # Send OTP
#     send_otp_sms(mobile, otp)

#     return Response({"message": "OTP sent for signin"}, status=200)

# # =====================
# # VERIFY SIGNIN OTP
# # =====================
# @api_view(["POST"])
# @parser_classes([JSONParser])
# def verify_signin_otp(request):
#     mobile = request.data.get("mobile")
#     otp_input = request.data.get("otp")

#     try:
#         otp_obj = OTP.objects.filter(
#             mobile=mobile,
#             otp=otp_input,
#             is_used=False
#         ).latest("id")
#     except OTP.DoesNotExist:
#         return Response({"error": "Invalid OTP"}, status=400)

#     if otp_obj.is_expired():
#         return Response({"error": "OTP expired"}, status=400)

#     otp_obj.is_used = True
#     otp_obj.save()
#     OTP.objects.filter(mobile=mobile).exclude(id=otp_obj.id).delete()

#     user = User.objects.get(mobile=mobile)
#     user.is_verified = True
#     user.save()

#     token = generate_jwt(user)

#     return Response({
#         "message": "Signin successful",
#         "token": token,
#         "role": user.role,
#         "onboarding_step": user.onboarding_step
#     }, status=200)
"""

@api_view(["POST"])
@parser_classes([JSONParser])
def set_password(request):
    user = get_user_from_token(request)
    if not user:
        return Response(
            {"error": "Invalid token"},
            status=status.HTTP_401_UNAUTHORIZED
        )

    password = request.data.get("password")
    confirm_password = request.data.get("confirm_password")

    if not password or not confirm_password:
        return Response(
            {"error": "Password and confirm password required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    if password != confirm_password:
        return Response(
            {"error": "Passwords do not match"},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not user.is_verified:
        return Response(
            {"error": "User not verified"},
            status=status.HTTP_400_BAD_REQUEST
        )

    user.set_password(password)
    user.save()

    return Response(
        {"status": status.HTTP_200_OK,"message": "Password set successfully"},
        status=status.HTTP_200_OK
    )
@api_view(["POST"])
@parser_classes([JSONParser])
def login_with_password(request):
    mobile = request.data.get("mobile")
    password = request.data.get("password")

    if not mobile or not password:
        return Response(
            {"error": "Mobile and password required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    try:
        user = User.objects.get(mobile=mobile)
    except User.DoesNotExist:
        return Response(
            {"error": "User not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    if not user.is_verified:
        return Response(
            {"error": "User not verified"},
            status=status.HTTP_403_FORBIDDEN
        )

    if not user.check_password(password):
        return Response(
            {"error": "Invalid password"},
            status=status.HTTP_401_UNAUTHORIZED
        )

    token = generate_jwt(user)

    return Response(
        {
            "status": status.HTTP_200_OK,
            "message": "Login successful",
            "token": token,
            "role": user.role,
            "onboarding_step": user.onboarding_step
        },
        status=status.HTTP_200_OK
    )
@api_view(["GET"])
def donor_profile_view(request):
    user = get_user_from_token(request)

    # If no JWT provided, allow lookup by `mobile` query param or JSON body for read-only profile access.
    if not user:
        mobile_q = request.GET.get("mobile")
        if not mobile_q:
            # try parse JSON body for mobile (clients sometimes send JSON with GET)
            try:
                raw = request.body.decode("utf-8") if isinstance(request.body, (bytes, bytearray)) else str(request.body)
                if raw:
                    body_json = json.loads(raw)
                    mobile_q = body_json.get("mobile")
            except Exception:
                mobile_q = None

        if mobile_q:
            user = User.objects.filter(mobile=mobile_q).first()
        else:
            return Response({"error": "Unauthorized: token or mobile required (use ?mobile=... or include JSON {\"mobile\":...})"}, status=401)
    
    # Try to find any DonorProfile for this user. Match by user relation first,
    # then fallback to profiles linked to the same mobile (some data may use mobile-linked profiles).
    # Prefer active, non-deleted donor profiles
    profile = DonorProfile.objects.filter(
        user=user,
        status="active",
        is_active=True,
        is_delete_requested=False
    ).order_by("-id").first()
    if not profile and getattr(user, 'mobile', None):
        profile = DonorProfile.objects.filter(
            user__mobile=user.mobile,
            status="active",
            is_active=True,
            is_delete_requested=False
        ).order_by("-id").first()

    # If still not found, try matching by common mobile variants (with country code or last-10)
    if not profile and getattr(user, 'mobile', None):
        raw_m = re.sub(r"\D", "", user.mobile or "")
        candidates = set()
        if len(raw_m) >= 10:
            last10 = raw_m[-10:]
            candidates.add(last10)
            candidates.add(f"+91{last10}")
            candidates.add(f"91{last10}")
        if raw_m:
            candidates.add(raw_m)

        for m in candidates:
            profile = DonorProfile.objects.filter(
                user__mobile=m,
                status="active",
                is_active=True,
                is_delete_requested=False
            ).order_by("-id").first()
            if profile:
                break

    # If the user is not explicitly a donor and there's no profile, deny access.
    if user.role != "donor" and not profile:
        return Response({"error": "Unauthorized"}, status=401)

    if not profile:
        # No profile exists; only allow if onboarding_step indicates completed or cancelled-delete restores
        if user.onboarding_step != "completed":
            cancelled_request = AccountDeleteRequest.objects.filter(
                user=user,
                status="CANCELLED"
            ).order_by("-requested_at").first()

            if cancelled_request:
                user.onboarding_step = "completed"
                user.is_active = True
                user.save()
            else:
                # If caller requests debug info, include diagnostic details to help troubleshooting
                if request.GET.get("debug"):
                    profiles_by_user = list(DonorProfile.objects.filter(user=user).values())
                    profiles_by_mobile = list(DonorProfile.objects.filter(user__mobile=getattr(user, 'mobile', None)).values())
                    debug_info = {
                        "error": "Onboarding not completed. Please complete donor onboarding first.",
                        "user_id": getattr(user, 'id', None),
                        "user_mobile": getattr(user, 'mobile', None),
                        "onboarding_step": getattr(user, 'onboarding_step', None),
                        "profiles_for_user": profiles_by_user,
                        "profiles_for_mobile": profiles_by_mobile
                    }
                    return Response(debug_info, status=403)

                return Response(
                    {"error": "Onboarding not completed. Please complete donor onboarding first."},
                    status=403
                )

        return Response({"error": "No active donor profile found. Please complete registration."}, status=404)

    # If the profile was marked for deletion or inactive, restore status for viewing
    try:
        prof_status = getattr(profile, 'status', None)
        if prof_status != "active":
            profile.status = "active"
            if hasattr(profile, 'is_delete_requested'):
                profile.is_delete_requested = False
            profile.save()
    except Exception:
        pass

    data = DonorProfileSerializer(profile).data
    data["mobile_verified"] = user.is_verified
    data["can_edit"] = profile.is_editable

    return Response({"status": status.HTTP_200_OK, "message": "Donor profile fetched successfully", "data": data}, status=200)



@api_view(["POST"])
def enable_donor_profile_edit(request):
    user = get_user_from_token(request)
    if not user:
        return Response({"status":"status.HTTP_401_UNAUTHORIZED","error": "Unauthorized"}, status=401)

    profile = DonorProfile.objects.filter(
        user=user,
        status="active",
        is_active=True
    ).first()

    if not profile:
        return Response({"status":"status.HTTP_404_NOT_FOUND","error": "Profile not found"}, status=404)

    profile.is_editable = True
    profile.save()

    return Response({"status": status.HTTP_200_OK, "title":"Donor Profile editable","message": "Editing enabled"}, status=200)


@api_view(["POST"])
def update_donor_profile(request):
    user = get_user_from_token(request)
    if not user:
        return Response({"status":"status.HTTP_401_UNAUTHORIZED","error": "Unauthorized"}, status=401)

    profile = DonorProfile.objects.filter(
        user=user,
        status="active",
        is_active=True
    ).first()

    if not profile:
        return Response({"status":"status.HTTP_404_NOT_FOUND","error": "Profile not found"}, status=404)

    if not profile.is_editable:
        return Response({"status":"status.HTTP_403_FORBIDDEN","error": "Edit not allowed"}, status=403)

    serializer = DonorProfileSerializer(
        profile, data=request.data, partial=True
    )

    if serializer.is_valid():
        donor = serializer.save()

        # 🔒 lock edit after save
        donor.is_editable = False

        # auto-verify
        donor.is_verified = True
        donor.account_status = "verified"

        user.is_verified = True
        user.save()

        donor.save()

        send_notification_sms(
            user.mobile,
            "Your profile information has been updated successfully."
        )

        return Response({"status": status.HTTP_200_OK,"title":"Donor Profile Updated","message": "Donor Profile updated successfully"}, status=200)

    return Response(serializer.errors, status=400)


@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser]) 
def remove_profile_pic(request):
    user = get_user_from_token(request)

    profile = DonorProfile.objects.filter(
    user=user,
    status="active",
    is_active=True
    ).first()

    if not profile:
        return Response({"error": "Profile not found"}, status=404)

    if profile.profile_pic:
        profile.profile_pic.delete(save=False)
        profile.profile_pic = None
        profile.save()

    return Response({"status": status.HTTP_200_OK,"title":"Donor Profile picture removed","message": "donor Profile picture removed successfully","success": True})


@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser]) 
def upload_profile_pic(request):
    user = get_user_from_token(request)
    if not user:
        return Response({"error": "Unauthorized"}, status=401)

    if "profile_pic" not in request.FILES:
        return Response({"error": "profile_pic file not found"}, status=400)

    file = request.FILES["profile_pic"]

    if file.size > 2 * 1024 * 1024:
        return Response({"error": "Max size 2MB"}, status=400)

    if not file.name.lower().endswith(("jpg", "jpeg", "png")):
        return Response({"error": "Invalid format"}, status=400)

    profile = DonorProfile.objects.filter(
    user=user,
    status="active",
    is_active=True
    ).first()

    if not profile:
        return Response({"error": "Active profile not found"}, status=404)

    profile.profile_pic = file
    profile.save()
    send_notification_sms(user.mobile,
    "Your Donor profile picture has been updated successfully.")


    return Response({
        "status": status.HTTP_200_OK,
        "title":"Donor Profile picture updated",
        "message": "Donor Profile picture updated successfully",
        "success": True,
        "url": profile.profile_pic.url
    })


@api_view(["GET"])
def view_profile_photo(request):
    user = get_user_from_token(request)

    try:
        profile = DonorProfile.objects.get(user=user)
    except DonorProfile.DoesNotExist:
        return Response({"error": "Profile not found"}, status=404)

    if not profile.profile_pic:
        return Response({"error": "No profile photo found"}, status=404)

    # Return only the image URL (API-friendly)
    return Response({
        "status": status.HTTP_200_OK,
        "title":"Donor profile picture",
        "donor_profile_pic": profile.profile_pic.url
    })


@api_view(["POST"])
def delete_account_request(request):
    user_id = request.data.get("user_id")
    reason = request.data.get("reason")
    confirm = request.data.get("confirm")  # "yes"

    if not user_id:
        return Response({"error": "user_id is required"}, status=400)

    if confirm != "yes":
        return Response({"message": "Account deletion cancelled"}, status=200)

    if not reason:
        return Response({"error": "Reason is required"}, status=400)

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({"error": "User not found"}, status=404)

    donor = DonorProfile.objects.filter(user=user).first()
    if not donor:
        return Response({"error": "Donor profile not found"}, status=404)

    # 🔥 Check ONLY for pending request
    pending_exists = AccountDeleteRequest.objects.filter(
        user=user,
        status="PENDING"
    ).exists()

    if pending_exists:
        return Response(
            {"status": status.HTTP_200_OK,"message": "Delete request already sent and pending approval"},
            status=200
        )

    # ✅ Create new delete request
    AccountDeleteRequest.objects.create(
        user=user,
        reason=reason,
        status="PENDING"
    )

    donor.is_delete_requested = True
    donor.save()

    AuditTrail.objects.create(
        user=user,
        action="Delete request created",
        performed_by="USER"
    )

    send_notification_sms(
        user.mobile,
        "Your account deletion request has been sent and is pending admin approval."
    )

    return Response(
        {
            "status": status.HTTP_200_OK,
            "message": "Delete account request sent successfully",
            "status": "PENDING_APPROVAL"
        },
        status=200
    )




@api_view(["POST"])
def cancel_delete_request(request):
    user_id = request.data.get("user_id")

    if not user_id:
        return Response({"error": "user_id is required"}, status=400)

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return Response({"error": "User not found"}, status=404)

    req = (
        AccountDeleteRequest.objects
        .filter(user=user, status="PENDING")
        .order_by("-requested_at")
        .first()
    )

    if not req:
        return Response({"message": "No pending request"}, status=400)

    # cancel request
    req.status = "CANCELLED"
    req.save()

    # RESTORE DONOR PROFILE STATE
    donor = DonorProfile.objects.filter(user=user).first()
    if donor:
        donor.is_delete_requested = False
        donor.status = "active"
        donor.is_active = True
        donor.save()

    # RESTORE USER ONBOARDING
    user.onboarding_step = "completed"
    user.is_active = True
    user.save()

    AuditTrail.objects.create(
        user=user,
        action="Delete request cancelled",
        performed_by="USER"
    )

    send_notification_sms(
        user.mobile,
        "Your account deletion request has been cancelled."
    )

    return Response({"status": status.HTTP_200_OK,"message": "Delete request cancelled"})



@api_view(["GET"])
#@permission_classes([IsAdminUser])
def list_delete_requests(request):
    status_filter = request.GET.get("status")

    qs = AccountDeleteRequest.objects.all()
    if status_filter:
        qs = qs.filter(status=status_filter)

    return Response({"status": status.HTTP_200_OK,"data": list(qs.values())})


@api_view(["POST"])
#@permission_classes([IsAdminUser])
def approve_delete_account(request, request_id):

    try:
        delete_request = AccountDeleteRequest.objects.get(id=request_id)
    except AccountDeleteRequest.DoesNotExist:
        return Response(
            {"error": "Delete request not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    user = delete_request.user

    delete_request.status = "APPROVED"
    delete_request.approved_at = timezone.now()
    delete_request.save()

    # 🔥 STEP 2: deactivate donor profile (keep history)
    DonorProfile.objects.filter(user=user,is_active=True).update(is_active=False,status="inactive")


    # soft delete user
    user.is_active = False
    user.is_deleted = True
    user.deleted_at = timezone.now()
    user.save()

    AuditTrail.objects.create(
        user=user,
        action="Delete request approved",
        performed_by="ADMIN"
    )

    send_notification_sms( user.mobile,
    "Your account deletion request has been approved. Your account has been deleted successfully.")
    
    return Response(
        {"status": status.HTTP_200_OK,"message": "Account deleted successfully"},
        status=status.HTTP_200_OK
    )


@api_view(["POST"])
def reject_delete_account(request, request_id):
    reject_reason = request.data.get("reason")

    if not reject_reason:
        return Response(
            {"error": "Reject reason is required"},
            status=status.HTTP_400_BAD_REQUEST
        )

    # ✅ FIX STARTS HERE
    delete_request = AccountDeleteRequest.objects.filter(id=request_id).first()

    if not delete_request:
        return Response(
            {"error": "Delete request not found"},
            status=status.HTTP_404_NOT_FOUND
        )

    if delete_request.status != "PENDING":
        return Response(
            {
                "error": f"Cannot reject request because status is '{delete_request.status}'"
            },
            status=status.HTTP_400_BAD_REQUEST
        )
    # ✅ FIX ENDS HERE

    delete_request.status = "REJECTED"
    delete_request.rejected_at = timezone.now()
    delete_request.reject_reason = reject_reason
    delete_request.save()

    donor = DonorProfile.objects.get(user=delete_request.user)
    donor.is_delete_requested = False
    donor.save()

    AuditTrail.objects.create(
        user=delete_request.user,
        action=f"Delete request rejected: {reject_reason}",
        performed_by="ADMIN"
    )

    send_notification_sms(
        delete_request.user.mobile,
        "Your account deletion request has been rejected by admin."
    )

    return Response(
        {
            "status": status.HTTP_200_OK,
            "message": "Delete account request rejected",
            "status": "REJECTED"
        },
        status=status.HTTP_200_OK
    )


def expire_old_requests():
    expiry = timezone.now() - timedelta(days=30)

    AccountDeleteRequest.objects.filter(
        status="PENDING",
        created_at__lt=expiry
    ).update(status="EXPIRED")

# @api_view(["POST"])
# def send_password_update_otp(request):
#     medium = request.data.get("medium")  # 'mobile' or 'email'

#     user = get_user_from_token(request)
#     if not user or user.role != "donor":
#         return Response({"error": "Unauthorized"}, status=401)

#     # Ensure medium is registered and verified
#     if medium == "mobile":
#         if not user.mobile or not user.is_verified:
#             return Response({"error": "Mobile not verified"}, status=400)
#         contact_value = user.mobile
#     elif medium == "email":
#         if not user.email or not user.is_verified:
#             return Response({"error": "Email not verified"}, status=400)
#         contact_value = user.email
#     else:
#         return Response({"error": "Invalid medium"}, status=400)

#     # Count OTPs sent in last 30 mins
#     recent_otps = PasswordOTP.objects.filter(
#         user=user,
#         medium=medium,
#         expires_at__gte=timezone.now()
#     )
#     if recent_otps.count() >= MAX_RESENDS:
#         return Response({"error": "OTP resend limit reached. Try after 30 minutes."}, status=429)

#     # Generate 4-digit numeric OTP
#     import random
#     otp_code = str(random.randint(1000, 9999))

#     # Create OTP entry
#     PasswordOTP.objects.create(
#         user=user,
#         medium=medium,
#         otp=otp_code,
#         expires_at=timezone.now() + timedelta(minutes=OTP_VALIDITY_MINUTES),
#         is_used=False,
#         attempts=0
#     )

#     # Send OTP via SMS/Email
#     if medium == "mobile":
#         send_otp_sms(contact_value, otp_code)

#     # Log in Donor AuditTrail
#     AuditTrail.objects.create(
#         user=user,
#         action=f"Password OTP sent via {medium}",
#         performed_by="USER"
#     )

#     return Response({"success": True, "message": f"OTP sent to your {medium}"})



@api_view(["POST"])
def update_password(request):
    otp_input = request.data.get("otp")
    new_password = request.data.get("new_password")
    confirm_password = request.data.get("confirm_password")

    user = get_user_from_token(request)
    if not user or user.role != "donor":
        return Response({"error": "Unauthorized"}, status=401)

    if not otp_input or not new_password or not confirm_password:
        return Response({"error": "All fields are required"}, status=400)

    if new_password != confirm_password:
        return Response({"error": "Passwords do not match"}, status=400)

    # Password policy
    password_pattern = r'^(?=.*[A-Z])(?=.*[0-9])(?=.*[!@#$%^&*()_\-+=]).{12,}$'
    if not re.match(password_pattern, new_password):
        return Response({"error": "Password must be 12+ chars with 1 uppercase, 1 number, 1 special char."}, status=400)

    # Check if password change is locked
    lock = PasswordLock2.objects.filter(user=user, unlock_at__gt=timezone.now()).first()
    if lock:
        return Response({"error": f"Password change locked until {lock.unlock_at}"}, status=403)

    # Fetch valid OTP
    otp_obj = PasswordOTP.objects.filter(user=user, otp=otp_input, is_used=False, expires_at__gte=timezone.now()).first()
    if not otp_obj:
        # Increment last pending OTP attempts
        last_otp = PasswordOTP.objects.filter(user=user, is_used=False).last()
        if last_otp:
            last_otp.attempts += 1
            last_otp.save()
            if last_otp.attempts >= MAX_OTP_ATTEMPTS:
                # Lock password change
                PasswordLock2.objects.create(
                    user=user,
                    locked_at=timezone.now(),
                    unlock_at=timezone.now() + timedelta(hours=LOCK_HOURS)
                )
        return Response({"error": "Invalid or expired OTP"}, status=400)

    # Check last 3 passwords
    recent_passwords = PasswordHistory2.objects.filter(user=user).order_by('-created_at')[:3]
    for ph in recent_passwords:
        if user.check_password(new_password):
            return Response({"error": "Cannot reuse last 3 passwords"}, status=400)

    # Update password atomically
    with transaction.atomic():
        user.set_password(new_password)
        user.last_password_updated_on = timezone.now()
        user.save()
        PasswordHistory2.objects.create(user=user, password_hash=user.password)

        # Mark OTP as used
        otp_obj.is_used = True
        otp_obj.save()

        # Log audit trail
        AuditTrail.objects.create(
            user=user,
            action=f"Password changed successfully via {otp_obj.medium}",
            performed_by="USER"
        )

        # Send notification
        if otp_obj.medium == "mobile":
            send_notification_sms(user.mobile, "Your password has been updated successfully.")

    return Response({"status": status.HTTP_200_OK,"success": True, "message": "Password updated successfully"})



#forgetpassword
# @api_view(["POST"])
# def forgot_password_request_otp(request):
#     identifier = request.data.get("identifier")  # mobile only

#     if not identifier:
#         return Response({"error": "Mobile number is required"}, status=400)

#     if not identifier.isdigit() or len(identifier) != 10:
#         return Response({"error": "Enter valid 10-digit mobile number"}, status=400)

#     user = User.objects.filter(mobile=identifier).first()

#     if not user:
#         return Response({"error": "User not found"}, status=404)

#     otp = random.randint(1000, 9999)

#     PasswordResetOTP.objects.filter(user=user).delete()

#     PasswordResetOTP.objects.create(
#         user=user,
#         otp_hash=make_password(str(otp)),
#         expires_at=timezone.now() + timedelta(minutes=5),
#         attempts=0,
#         # is_used=False
#     )

#     send_otp_sms(user.mobile, otp)

#     return Response({"message": "OTP sent successfully"})


# @api_view(["POST"])
# def verify_forgot_password_otp(request):
#     mobile = request.data.get("mobile")
#     otp = request.data.get("otp")

#     if not mobile or not otp:
#         return Response({"error": "Mobile and OTP required"}, status=400)

#     user = User.objects.filter(mobile=mobile).first()

#     if not user:
#         return Response({"error": "User not found"}, status=404)

#     record = PasswordResetOTP.objects.filter(
#         user=user,
#         # is_used=False
#     ).order_by("-created_at").first()

#     if not record:
#         return Response({"error": "OTP not found"}, status=400)

#     if timezone.now() > record.expires_at:
#         return Response({"error": "OTP expired"}, status=400)

#     if record.attempts >= 3:
#         return Response({"error": "OTP attempts exceeded"}, status=403)

#     if not check_password(str(otp), record.otp_hash):
#         record.attempts += 1
#         record.save()
#         return Response({"error": "Incorrect OTP"}, status=400)

#     # record.is_used = True
#     record.verified_at = timezone.now()
#     record.save()

#     return Response({"message": "OTP verified successfully"})



@api_view(["POST"])
def reset_password(request):
    otp = request.data.get("otp")
    new_password = request.data.get("new_password")
    confirm_password = request.data.get("confirm_password")

    # 1️⃣ Basic validations
    if not otp:
        return Response({"error": "OTP is required"}, status=400)

    if new_password != confirm_password:
        return Response({"error": "Passwords do not match"}, status=400)

    error = validate_password_rules(new_password)
    if error:
        return Response({"error": error}, status=400)

    # 2️⃣ Get latest valid OTP
    try:
        otp_record = PasswordResetOTP.objects.filter(
            # is_used=False
        ).latest("id")
    except PasswordResetOTP.DoesNotExist:
        return Response({"error": "Invalid OTP"}, status=400)

    # 3️⃣ Verify OTP
    if not check_password(str(otp), otp_record.otp_hash):
        return Response({"error": "Incorrect OTP"}, status=400)

    if otp_record.expires_at < timezone.now():
        return Response({"error": "OTP expired"}, status=400)

    user = otp_record.user

    # 4️⃣ Prevent password reuse
    if check_password(new_password, user.password):
        return Response(
            {"error": "New password cannot be same as old"},
            status=400
        )

    # 5️⃣ Update password
    user.set_password(new_password)
    user.password_last_changed_at = timezone.now()
    user.password_change_method = "FORGOT_PASSWORD"
    user.save()

    # 6️⃣ Invalidate OTP
    # otp_record.is_used = True
    otp_record.used_at = timezone.now()
    otp_record.save()

    # 7️⃣ Notify user
    notify_password_changed(user)

    return Response(
        {"status": status.HTTP_200_OK,"message": "Password updated successfully"},
        status=200
    )




# import re
# from datetime import datetime, date
# from django.utils import timezone
# from rest_framework.decorators import api_view
# from rest_framework.response import Response

# from .models import (
#     CharityProfile,
#     CharityAddress,
#     CharityPreference,
#     ActivityLog
# )
# from .utils import generate_charity_id



# =====================================================
# CHARITY ONBOARDING 
# =====================================================
@api_view(["POST"])
def charity_onboarding(request):
    user = get_user_from_token(request)

    if not user or user.role != "charity":
        return Response({"success": False, "message": "Unauthorized"}, status=401)

    data = request.data

    full_name = data.get("full_name", "").strip()
    email = data.get("email", "").strip()
    designation = data.get("designation", "").strip()
    organization_name = data.get("organization_name", "").strip()
    category = data.get("category")
    mobile = data.get("mobile", "").strip()
    pincode = data.get("pincode", "").strip()

    # -------- VALIDATIONS (EXCEL MATCH) --------
    if not re.match(r"^[A-Za-z ]{3,50}$", full_name):
        return Response({"success": False, "message": "Enter a valid full name"})

    if not re.match(r"^[A-Za-z ]{2,30}$", designation):
        return Response({"success": False, "message": "Enter a valid designation"})

    if not re.match(r"^\d{10}$", mobile):
        return Response({"success": False, "message": "Enter a valid mobile number"})

    if not re.match(r"^[\w\.-]+@[\w\.-]+\.\w+$", email):
        return Response({"success": False, "message": "Enter a valid email address"})

    if len(organization_name) < 3:
        return Response({"success": False, "message": "Enter valid organization name"})

    if category not in ["NGO", "Trust", "Society"]:
        return Response({"success": False, "message": "Select valid category"})

    if not re.match(r"^\d{6}$", pincode):
        return Response({"success": False, "message": "Enter valid pincode"})

    charity, created = CharityProfile.objects.get_or_create(
        user=user,
        defaults={
            'is_deleted': False,
            'is_active': True
        }
    )

    # If profile was previously deleted, create a new one (new version)
    if charity.is_deleted:
        # Create a new charity profile version for this user
        charity = CharityProfile.objects.create(
            user=user,
            is_deleted=False,
            is_active=True
        )
    # If profile was previously inactive, reactivate it
    elif not charity.is_active:
        charity.is_deleted = False
        charity.is_active = True

    if not charity.charity_id:
        charity.charity_id = generate_charity_id()

    charity.contact_name = full_name
    charity.email = email
    charity.mobile = mobile
    charity.designation = designation
    charity.organization_name = organization_name
    charity.category = category
    # Mark charity profile as verified immediately when id is assigned
    charity.profile_status = "Active"
    charity.is_verified = True
    charity.is_active = True
    charity.last_updated_on = timezone.now()
    charity.save()

    print(f"[DEBUG ONBOARDING] Created charity: {charity.id}, user: {user.id}, is_deleted: {charity.is_deleted}, is_active: {charity.is_active}")

    user.onboarding_step = "completed"
    user.save()

    ActivityLog.objects.create(
        charity=charity,
        user=user,
        action="Charity Onboarding Completed",
        new_value="Initial onboarding submitted"
    )

    token = generate_jwt(user)

    return Response({
        "status": status.HTTP_200_OK,
        "success": True,
        "charity_id": charity.charity_id,
        "token": token
    })


# =====================================================
# GET CHARITY PROFILE (AUTO-POPULATE UI)
# =====================================================
@api_view(["GET"])
def get_charity_profile(request):
    user = get_user_from_token(request)

    # If no JWT, allow lookup by mobile query param or JSON body for read-only access
    if not user:
        mobile_q = request.GET.get("mobile")
        if not mobile_q:
            try:
                raw = request.body.decode("utf-8") if isinstance(request.body, (bytes, bytearray)) else str(request.body)
                if raw:
                    body_json = json.loads(raw)
                    mobile_q = body_json.get("mobile")
            except Exception:
                mobile_q = None

        if mobile_q:
            user = User.objects.filter(mobile=mobile_q).first()
        else:
            print(f"[DEBUG] Auth failed: user is None")
            return Response({"success": False, "error": "token or mobile required"}, status=401)

    # Allow access when a CharityProfile exists even if user.role isn't 'charity'
    charity = CharityProfile.objects.filter(
        user=user,
        is_deleted=False
    ).order_by("-created_at").first()

    if not charity and user.role != "charity":
        print(f"[DEBUG] Auth failed: user={user}, role={user.role if user else 'None'}")
        return Response({"success": False}, status=401)

    print(f"[DEBUG] User ID: {user.id}, Role: {user.role}")
    
    print(f"[DEBUG] Query result: {charity}")
    print(f"[DEBUG] All profiles for user: {CharityProfile.objects.filter(user=user).values()}")

    if not charity:
        print(f"[DEBUG] Profile not found for user {user.id}")
        return Response({"success": False, "message": "Profile not found"}, status=404)

    address = CharityAddress.objects.filter(charity=charity, is_active=True).first()
    pref = CharityPreference.objects.filter(charity=charity).first()

    return Response({
        "status": status.HTTP_200_OK,
        "charity_id": charity.charity_id,
        "verified": charity.is_verified,

        "full_name": charity.contact_name,
        "designation": charity.designation,
        "email": charity.email,
        "mobile": charity.mobile,
        "alternate_mobile": charity.alternate_mobile,
        "gender": charity.gender,
        "dob": charity.dob,
        "organization_name": charity.organization_name,
        "category": charity.category,
        "profile_status": charity.profile_status,

        "address": address.address if address else "",
        "address_type": address.address_type if address else "Work",
        "city": address.city if address else "",
        "state": address.state if address else "",
        "pincode": address.pincode if address else "",

        "donation_interests": pref.donation_interests if pref else []
    })


# =====================================================
# UPDATE CHARITY PROFILE (
# =====================================================
@api_view(["POST"])
def update_charity_profile(request):
    user = get_user_from_token(request)

    if not user or user.role != "charity":
        return Response({"success": False}, status=401)

    data = request.data

    current = CharityProfile.objects.filter(
        user=user,
        is_deleted=False
    ).first()

    if not current:
        return Response({"success": False, "message": "Profile not found"}, status=404)

    if current.profile_status == "Under Verification":
        return Response({
            "success": False,
            "message": "Profile update under verification"
        })

    # -------- VALIDATIONS --------
    alt = data.get("alternate_mobile")
    if alt:
        if not re.match(r"^\d{10}$", alt):
            return Response({"success": False, "message": "Invalid alternate number"})
        if alt == data.get("mobile", current.mobile):
            return Response({"success": False, "message": "Alternate cannot match primary"})

    if data.get("gender") and data.get("gender") not in ["Male", "Female", "Others"]:
        return Response({"success": False, "message": "Select valid gender"})

    if data.get("dob"):
        dob = datetime.strptime(data.get("dob"), "%Y-%m-%d").date()
        if dob > date.today():
            return Response({"success": False, "message": "DOB cannot be future date"})
        if (date.today() - dob).days // 365 < 18:
            return Response({"success": False, "message": "Age must be 18+"})

    # -------- VERSIONING --------
    CharityProfile.objects.filter(user=user, is_active=True).update(is_active=False)

    new_profile = CharityProfile.objects.create(
        user=user,
        charity_id=current.charity_id,
        contact_name=data.get("full_name", current.contact_name),
        email=data.get("email", current.email),
        mobile=data.get("mobile", current.mobile),
        alternate_mobile=alt or current.alternate_mobile,
        designation=data.get("designation", current.designation),
        gender=data.get("gender", current.gender),
        dob=data.get("dob", current.dob),
        organization_name=data.get("organization_name", current.organization_name),
        category=data.get("category", current.category),
        profile_status="Under Verification",
        is_verified=False,
        is_active=True
    )

    CharityAddress.objects.filter(charity=current, is_active=True).update(is_active=False)

    CharityAddress.objects.create(
        charity=new_profile,
        address_type=data.get("address_type", "Work"),
        address=data.get("address"),
        city=data.get("city"),
        state=data.get("state"),
        pincode=data.get("pincode"),
        is_active=True
    )

    ActivityLog.objects.create(
        charity=new_profile,
        user=user,
        action="Charity Profile Updated",
        old_value="Old profile deactivated",
        new_value="New profile created"
    )

    # OPTIONAL SMS
    # send_sms(new_profile.mobile, "Your profile has been updated")

    return Response({
        "status": status.HTTP_200_OK,
        "success": True,
        "message": "Profile updated and sent for verification"
    })

# =====================================================
# UPDATE DONATION PREFERENCES
# =====================================================
@api_view(["POST"])
def update_charity_preferences(request):
    user = get_user_from_token(request)

    if not user or user.role != "charity":
        return Response({"success": False}, status=401)

    charity = CharityProfile.objects.filter(user=user, is_active=True).first()

    if charity.profile_status == "Under Verification":
        return Response({"success": False, "message": "Profile under verification"})

    interests = request.data.get("donation_interests")

    if not interests or not isinstance(interests, list):
        return Response({"success": False, "message": "Select at least one interest"})

    pref, _ = CharityPreference.objects.get_or_create(charity=charity)

    old = pref.donation_interests
    pref.donation_interests = interests
    pref.save()

    ActivityLog.objects.create(
        charity=charity,
        user=user,
        action="Donation Preferences Updated",
        old_value=str(old),
        new_value=str(interests)
    )

    return Response({"status": status.HTTP_200_OK,"success": True})


@api_view(["POST"])
def upload_charity_profile_pic(request):
    user = get_user_from_token(request)

    if not user or user.role != "charity":
        return Response(
            {"success": False, "message": "Unauthorized"},
            status=401
        )

    file = request.FILES.get("image")

    if not file:
        return Response(
            {"success": False, "message": "Image file is required"},
            status=400
        )

    #  Max 2MB
    if file.size > 2 * 1024 * 1024:
        return Response(
            {"success": False, "message": "Max image size is 2MB"},
            status=400
        )

    #  Allowed formats
    if not file.name.lower().endswith(("jpg", "jpeg", "png")):
        return Response(
            {
                "success": False,
                "message": "Only JPG, JPEG, PNG images allowed"
            },
            status=400
        )

    #  Save image
    user.profile_photo = file
    user.save()

    ActivityLog.objects.create(
        charity=user.charity_profile.first(),
        user=user,
        action="Profile Picture Uploaded",
        old_value="",
        new_value="Profile photo updated"
    )

    return Response(
        {
            "status": status.HTTP_200_OK,
            "success": True,
            "message": "Profile picture uploaded successfully",
            "profile_photo": user.profile_photo.url
        },
        status=status.HTTP_200_OK
    )



@api_view(["POST"])
def remove_charity_profile_pic(request):
    user = get_user_from_token(request)

    if not user or user.role != "charity":
        return Response(
            {"success": False, "message": "Unauthorized"},
            status=401
        )

    if user.profile_photo:
        user.profile_photo.delete(save=False)
        user.profile_photo = None
        user.save()

        ActivityLog.objects.create(
            charity=user.charity_profile.first(),
            user=user,
            action="Profile Picture Removed",
            old_value="",
            new_value="Removed"
        )

    return Response(
        {
            "status": status.HTTP_200_OK,
            "success": True,
            "message": "Profile picture removed successfully"
        },
        status=status.HTTP_200_OK
    ) 


@api_view(["POST"])
def request_charity_delete(request):
    user = get_user_from_token(request)

    if not user or user.role != "charity":
        return Response({"error": "Only charity can request delete"}, status=403)

    charity = CharityProfile.objects.filter(
        user=user,
        is_deleted=False
    ).order_by("-created_at").first()

    if not charity:
        return Response({"error": "Charity profile not found"}, status=404)

    # Check only for PENDING requests (not rejected, approved, or cancelled)
    if AccountDeleteRequest2.objects.filter(
        charity=charity,
        approved__isnull=True,  # Only pending requests
        is_cancelled=False  # Exclude cancelled requests
    ).exists():
        return Response(
            {"message": "Delete request already pending"},
            status=200
        )

    AccountDeleteRequest2.objects.create(charity=charity)

    charity.profile_status = "Deletion Requested"
    charity.save()

    ActivityLog.objects.create(
        charity=charity,
        user=user,
        action="Charity delete request created"
    )

    send_notification_sms(
        user.mobile,
        "Your charity account deletion request has been submitted for admin approval."
    )

    return Response({
        "status": status.HTTP_200_OK,
        "message": "Delete request submitted",
        "status": "PENDING_APPROVAL"
    })


@api_view(["POST"])
def cancel_charity_delete(request):
    user = get_user_from_token(request)

    if not user or user.role != "charity":
        return Response({"error": "Unauthorized"}, status=401)

    charity = CharityProfile.objects.filter(user=user).first()
    if not charity:
        return Response({"error": "Charity profile not found"}, status=404)

    # Only cancel if pending (approved is NULL and not already cancelled)
    delete_req = AccountDeleteRequest2.objects.filter(
        charity=charity,
        approved__isnull=True,  # Only pending requests
        is_cancelled=False  # Not already cancelled
    ).first()

    if not delete_req:
        return Response({"message": "No pending delete request"}, status=400)

    # Mark as cancelled instead of deleting
    delete_req.is_cancelled = True
    delete_req.cancelled_on = timezone.now()
    delete_req.save()

    charity.profile_status = "Active"
    charity.is_active = True
    charity.is_deleted = False
    charity.save()

    ActivityLog.objects.create(
        charity=charity,
        user=user,
        action="Charity delete request cancelled",
        old_value="Deletion Requested",
        new_value="Active"
    )

    return Response({"status": status.HTTP_200_OK,"message": "Delete request cancelled"})

@api_view(["GET"])
def list_charity_delete_requests(request):
    status_filter = request.GET.get("status")  # expected: PENDING / APPROVED / REJECTED / CANCELLED

    qs = AccountDeleteRequest2.objects.select_related("charity").all()
    if status_filter:
        sf = status_filter.upper()
        if sf == "PENDING":
            qs = qs.filter(approved__isnull=True, is_cancelled=False)
        elif sf == "APPROVED":
            qs = qs.filter(approved=True)
        elif sf == "REJECTED":
            qs = qs.filter(approved=False)
        elif sf == "CANCELLED":
            qs = qs.filter(is_cancelled=True)

    data = []
    for req in qs.order_by("-requested_on"):
        if req.is_cancelled:
            status = "CANCELLED"
        elif req.approved is None:
            status = "PENDING"
        elif req.approved:
            status = "APPROVED"
        else:
            status = "REJECTED"

        data.append({
            "id": req.id,
            "charity_id": getattr(req.charity, "charity_id", None),
            "charity_name": getattr(req.charity, "organization_name", None),
            "requested_on": req.requested_on,
            "status": status,
            "approved": req.approved,
            "approved_on": req.approved_on,
            "cancelled_on": req.cancelled_on,
            "reject_reason": req.reject_reason,
        })

    return Response({"status": status.HTTP_200_OK,"data": data})



@api_view(["POST"])
def approve_charity_delete(request, request_id):
    delete_request = AccountDeleteRequest2.objects.filter(
        id=request_id,
        approved__isnull=True
    ).first()

    if not delete_request:
        return Response({"error": "Delete request not found"}, status=404)

    charity = delete_request.charity
    user = charity.user

    delete_request.approved = True
    delete_request.approved_on = timezone.now()
    delete_request.save()

    # Soft delete: Mark old charity profile as deleted (but keep it in DB)
    CharityProfile.objects.filter(id=charity.id).update(
        is_active=False,
        is_deleted=True,
        profile_status="Deleted"
    )

    # User can sign up again with same mobile - they can create a new charity profile
    # Keep user in database but mark as inactive (soft delete)
    user.is_active = False
    user.is_deleted = True
    user.deleted_at = timezone.now()
    user.role = None  # Clear role so they can select it again during signup
    user.onboarding_step = "role"
    user.save()

    ActivityLog.objects.create(
        charity=charity,
        user=user,
        action="Charity delete request approved",
        old_value="Deletion Requested",
        new_value="Deleted"
    )

    send_notification_sms(
        user.mobile,
        "Your charity account deletion request has been approved."
    )

    return Response({"status": status.HTTP_200_OK,"message": "Charity account deleted successfully"})

@api_view(["POST"])
def reject_charity_delete(request, request_id):
    # Accept reason either in JSON body or as query param
    reject_reason = request.data.get("reason") or request.query_params.get("reason")

    if not reject_reason:
        return Response({"error": "Reject reason is required"}, status=400)

    delete_request = AccountDeleteRequest2.objects.filter(
        id=request_id,
        approved__isnull=True
    ).first()

    if not delete_request:
        return Response({"error": "Delete request not found"}, status=404)

    charity = delete_request.charity

    delete_request.approved = False
    delete_request.approved_on = timezone.now()
    delete_request.reject_reason = reject_reason
    delete_request.save()

    # Restore charity status
    charity.profile_status = "Active"
    charity.is_active = True
    charity.is_deleted = False
    charity.save()

    ActivityLog.objects.create(
        charity=charity,
        user=charity.user,
        action=f"Charity delete request rejected: {reject_reason}",
        old_value="Deletion Requested",
        new_value="Active"
    )

    send_notification_sms(
        charity.user.mobile,
        "Your charity account deletion request has been rejected by admin."
    )

    return Response({
        "status": status.HTTP_200_OK,
        "message": "Delete request rejected",
        "status": "REJECTED"
    })


# @api_view(["POST"])
# def send_charity_password_update_otp(request):
#     medium = request.data.get("medium")  # "mobile" or "email"

#     # get user
#     user = get_user_from_token(request)
#     if not user:
#         return Response({"error": "Unauthorized"}, status=401)

#     if medium == "mobile":
#         if not user.mobile or not user.is_verified:
#             return Response({"error": "Mobile not verified"}, status=400)
#         value = user.mobile
#     elif medium == "email":
#         if not user.email or not user.is_verified:
#             return Response({"error": "Email not verified"}, status=400)
#         value = user.email
#     else:
#         return Response({"error": "Invalid medium"}, status=400)

#     # Check resend limit (max 5 per 30 minutes)
#     recent_otps = PasswordOTP2.objects.filter(
#         user=user,
#         medium=medium,
#         created_at__gte=timezone.now() - timedelta(minutes=30)
#     )
#     if recent_otps.count() >= 5:
#         return Response({"error": "OTP resend limit reached. Try after 30 mins."}, status=429)

#     # Generate OTP
#     import random
#     otp_code = str(random.randint(1000, 9999))  # 4-digit numeric

#     # Save OTP
#     PasswordOTP2.objects.create(
#         user=user,
#         otp_code=otp_code,
#         medium=medium,
#         expiry_time=timezone.now() + timedelta(minutes=30),
#         attempts=0,
#         resend_count=recent_otps.count(),
#         status="PENDING"
#     )

#     # Send OTP (SMS or Email)
#     if medium == "mobile":
#         send_otp_sms(user.mobile, otp_code)

#     # Log activity
#     if user.role == "donor":
#         AuditTrail.objects.create(user=user, action=f"OTP sent via {medium}", performed_by="USER")
#     else:  # Charity
#         ActivityLog.objects.create(charity=user.CharityProfile, user=user, action=f"OTP sent via {medium}")

#     return Response({"success": True, "message": f"OTP sent via {medium}"})


@api_view(["POST"])
def update_charity_password(request):
    otp_input = request.data.get("otp")
    new_password = request.data.get("new_password")
    confirm_password = request.data.get("confirm_password")

    user = get_user_from_token(request)
    if not user:
        return Response({"error": "Unauthorized"}, status=401)

    # Check password match
    if new_password != confirm_password:
        return Response({"error": "Passwords do not match"}, status=400)

    # Check password policy
    pattern = r'^(?=.*[A-Z])(?=.*[0-9])(?=.*[!@#$%^&*()_\-+=]).{12,}$'
    if not re.match(pattern, new_password):
        return Response({"error": "Password must be 12+ chars, include 1 uppercase, 1 number, 1 special char."}, status=400)

    # Fetch OTP
    otp_obj = PasswordOTP.objects.filter(
        user=user,
        otp_code=otp_input,
        status="PENDING",
        expiry_time__gte=timezone.now()
    ).first()

    if not otp_obj:
        # Increment failed attempts
        last_failed = PasswordOTP.objects.filter(user=user, status="PENDING").last()
        if last_failed:
            last_failed.attempts += 1
            last_failed.save()
            if last_failed.attempts >= 5:
                # Lock password change
                PasswordLock2.objects.create(
                    user=user,
                    locked_at=timezone.now(),
                    unlock_at=timezone.now() + timedelta(hours=24)
                )
        return Response({"error": "Invalid or expired OTP"}, status=400)

    # Check lock
    lock = PasswordLock2.objects.filter(user=user, unlock_at__gt=timezone.now()).first()
    if lock:
        return Response({"error": "Password update locked due to multiple failures. Try after 24 hours."}, status=403)

    # Check password history (last 3)
    recent_passwords = PasswordHistory2.objects.filter(user=user).order_by('-created_at')[:3]
    for ph in recent_passwords:
        if user.check_password(new_password):
            return Response({"error": "Cannot reuse last 3 passwords"}, status=400)

    with transaction.atomic():
        # Update password
        user.set_password(new_password)
        user.save()
        PasswordHistory2.objects.create(user=user, password_hash=user.password)
        otp_obj.status = "USED"
        otp_obj.save()

        # Log activity
        if user.role == "donor":
            AuditTrail.objects.create(user=user, action="Password updated", performed_by="USER")
        else:
            ActivityLog.objects.create(charity=user.CharityProfile, user=user, action="Password updated")

        # Send notification
        if user.role == "donor":
            send_notification_sms(user.mobile, "Your password has been updated successfully.")

    return Response({"status": status.HTTP_200_OK,"success": True, "message": "Password updated successfully"})





#charityblogs

@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
@authentication_classes([])  # disable DRF auth here; we use custom JWT helper
def charity_create_blog(request):
    # Use form data for multipart requests and authenticate via token
    data = request.POST
    user = get_user_from_token(request)
    if not user:
        return Response({"error": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)

    # Only admin/staff/superuser may create blogs
    if not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin"):
        return Response({"error": "Admin privileges required to create blogs"}, status=status.HTTP_403_FORBIDDEN)

    # ---- Required Fields ----
    required_fields = [
        "title",
        "short_description",
        "main_content",
        "category_type",
        "blog_type",
        "profile_type",
        "publish_status",
        "cover_image"
    ]

    for field in required_fields:
        if field == "cover_image":
            if "cover_image" not in request.FILES:
                return Response({
                    "error": f"{field} is required",
                    "debug_post_keys": list(data.keys()),
                    "debug_files": list(request.FILES.keys())
                }, status=status.HTTP_400_BAD_REQUEST)
            continue
        if field not in data:
            return Response({
                "error": f"{field} is required",
                "debug_post_keys": list(data.keys()),
                "debug_files": list(request.FILES.keys())
            }, status=status.HTTP_400_BAD_REQUEST)

    # ---- Publish Status validation ----
    publish_status = data.get("publish_status")
    if publish_status not in ["DRAFT", "PUBLISHED", "ARCHIVED"]:
        return Response({"error": "Invalid publish status. Choose from DRAFT, PUBLISHED, ARCHIVED"}, status=400)

    # ---- Publish Date validation (mandatory if status = PUBLISHED) ----
    publish_date = data.get("publish_date")
    if publish_status == "PUBLISHED" and not publish_date:
        return Response({"error": "Publish date is mandatory when status is PUBLISHED"}, status=400)

    # ---- Schedule Publish validation ----
    schedule_publish = str(data.get("schedule_publish", "false")).lower() in ["true", "1", "yes"]
    if schedule_publish:
        if not publish_date:
            return Response({"error": "Publish date required for scheduled publish"}, status=400)
        try:
            # Ensure publish_date is in future if scheduled
            if isinstance(publish_date, str):
                pub_dt = datetime.fromisoformat(publish_date.replace('Z', '+00:00'))
            else:
                pub_dt = publish_date
            if pub_dt <= timezone.now():
                return Response({"error": "Scheduled publish date must be in the future"}, status=400)
        except Exception as e:
            return Response({"error": f"Invalid publish date format: {str(e)}"}, status=400)

    # ---- Featured Blog validation (allowed only if status = PUBLISHED) ----
    featured_blog = str(data.get("featured_blog", "false")).lower() in ["true", "1", "yes"]
    if featured_blog and publish_status != "PUBLISHED":
        return Response({"error": "Only published blogs can be featured"}, status=400)

    # ---- Prepare file fields ----
    cover_image_file = request.FILES.get("cover_image")
    video_file_obj = request.FILES.get("video_file")
    pdf_file_obj = request.FILES.get("pdf_attachment")

    blog = CharityBlog.objects.create(
        title=data["title"],
        short_description=data["short_description"],
        main_content=data["main_content"],
        category_type_id=data["category_type"],
        blog_type_id=data["blog_type"],
        profile_type=data["profile_type"],
        cover_image=cover_image_file,
        video_file=video_file_obj,
        video_url=data.get("video_url"),
        pdf_attachment=pdf_file_obj,
        publish_status=publish_status,
        publish_date=publish_date,
        schedule_publish=schedule_publish,
        featured_blog=featured_blog,
        status_change_reason=data.get("status_change_reason"),
        author=user  # Admin user who is creating the blog
    )

    # ---- Additional Images ----
    images = request.FILES.getlist("additional_images")
    for img in images:
        CharityBlogAdditionalImage.objects.create(blog=blog, additional_image=img)

    return Response({"status": status.HTTP_200_OK,"message": "Blog created successfully", "blog_id": blog.id}, status=status.HTTP_200_OK)

@api_view(["GET"])
def charity_review_blog_list(request):
    user = get_user_from_token(request)
    if not user or not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin"):
        return Response({"error": "Admin privileges required"}, status=status.HTTP_403_FORBIDDEN)

    qs = CharityBlog.objects.all().order_by("-created_at")

    # Build detailed response for each blog
    blogs_data = []
    for blog in qs:
        additional_images = CharityBlogAdditionalImage.objects.filter(blog=blog).values_list('additional_image', flat=True)
        total_likes = CharityBlogLike.objects.filter(blog=blog).count()
        total_reports = CharityBlogReport.objects.filter(blog=blog).count()

        blog_detail = {
            "id": blog.id,
            "title": blog.title,
            "short_description": blog.short_description,
            "main_content": blog.main_content,
            "category_type": {
                "id": blog.category_type.id,
                "name": blog.category_type.category_type_name
            },
            "blog_type": {
                "id": blog.blog_type.id,
                "name": blog.blog_type.blog_type_name
            },
            "profile_type": blog.profile_type,
            "publish_status": blog.publish_status,
            "publish_date": blog.publish_date,
            "featured_blog": blog.featured_blog,
            "cover_image": blog.cover_image.url if blog.cover_image else None,
            "media_attachments": {
                "additional_images": [img for img in additional_images],
                "video_file": blog.video_file.url if blog.video_file else None,
                "video_url": blog.video_url,
                "pdf_attachment": blog.pdf_attachment.url if blog.pdf_attachment else None
            },
            "total_views": blog.view_count,
            "total_likes": total_likes,
            "total_reports": total_reports,
            "created_by": {
                "id": blog.author.id,
                "mobile": blog.author.mobile,
                "role": blog.author.role
            },
            "created_at": blog.created_at,
            "updated_at": blog.updated_at,
            "status_change_reason": blog.status_change_reason
        }
        blogs_data.append(blog_detail)

    return Response({"status": status.HTTP_200_OK, "data": blogs_data})

@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
def charity_edit_blog(request, blog_id):
    user = get_user_from_token(request)
    if not user or not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin"):
        return Response({"error": "Admin privileges required to edit blogs"}, status=status.HTTP_403_FORBIDDEN)

    blog = get_object_or_404(CharityBlog, id=blog_id)

    # Handle file uploads for cover image
    data = request.POST.dict() if hasattr(request, 'POST') else request.data
    
    # Convert string booleans to actual booleans
    if "featured_blog" in data:
        data["featured_blog"] = data["featured_blog"].lower() in ["true", "1", "yes"]
    
    if "cover_image" in request.FILES:
        data["cover_image"] = request.FILES["cover_image"]
    if "video_file" in request.FILES:
        data["video_file"] = request.FILES["video_file"]
    if "pdf_attachment" in request.FILES:
        data["pdf_attachment"] = request.FILES["pdf_attachment"]

    serializer = CharityBlogDetailSerializer(
        blog,
        data=data,
        partial=True
    )

    if serializer.is_valid():
        # Manually handle featured_blog boolean conversion
        if "featured_blog" in data:
            blog.featured_blog = data["featured_blog"] in [True, "true", "1", "yes", True]
        
        updated_blog = serializer.save()
        
        # Ensure featured_blog is set
        if "featured_blog" in data:
            updated_blog.featured_blog = data["featured_blog"] in [True, "true", "1", "yes", True]
            updated_blog.save()
        
        # ---- Handle Additional Images ----
        # If new additional_images provided, replace existing ones
        if "additional_images" in request.FILES or "clear_additional_images" in data:
            # Clear existing additional images
            CharityBlogAdditionalImage.objects.filter(blog=updated_blog).delete()
            # Add new ones
            images = request.FILES.getlist("additional_images")
            for img in images:
                CharityBlogAdditionalImage.objects.create(blog=updated_blog, additional_image=img)
        
        # Return full detail response
        additional_images = CharityBlogAdditionalImage.objects.filter(blog=updated_blog).values_list('additional_image', flat=True)
        total_likes = CharityBlogLike.objects.filter(blog=updated_blog).count()
        total_reports = CharityBlogReport.objects.filter(blog=updated_blog).count()

        response_data = {
            "id": updated_blog.id,
            "title": updated_blog.title,
            "short_description": updated_blog.short_description,
            "main_content": updated_blog.main_content,
            "category_type": {
                "id": updated_blog.category_type.id,
                "name": updated_blog.category_type.category_type_name
            },
            "blog_type": {
                "id": updated_blog.blog_type.id,
                "name": updated_blog.blog_type.blog_type_name
            },
            "profile_type": updated_blog.profile_type,
            "publish_status": updated_blog.publish_status,
            "publish_date": updated_blog.publish_date,
            "featured_blog": updated_blog.featured_blog,
            "cover_image": updated_blog.cover_image.url if updated_blog.cover_image else None,
            "media_attachments": {
                "additional_images": [img for img in additional_images],
                "video_file": updated_blog.video_file.url if updated_blog.video_file else None,
                "video_url": updated_blog.video_url,
                "pdf_attachment": updated_blog.pdf_attachment.url if updated_blog.pdf_attachment else None
            },
            "total_views": updated_blog.view_count,
            "total_likes": total_likes,
            "total_reports": total_reports,
            "created_by": {
                "id": updated_blog.author.id,
                "mobile": updated_blog.author.mobile,
                "role": updated_blog.author.role
            },
            "created_at": updated_blog.created_at,
            "updated_at": updated_blog.updated_at,
            "status_change_reason": updated_blog.status_change_reason,
            "message": "Blog updated successfully"
        }
        
        return Response({"status": status.HTTP_200_OK, "data": response_data}, status=status.HTTP_200_OK)

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["POST"])
def charity_approve_blog(request, blog_id):
    user = get_user_from_token(request)
    if not user or not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin"):
        return Response({"error": "Admin privileges required"}, status=status.HTTP_403_FORBIDDEN)

    blog = get_object_or_404(CharityBlog, id=blog_id)
    blog.publish_status = "PUBLISHED"
    blog.status_change_reason = request.data.get("reason") or blog.status_change_reason
    blog.save()
    return Response({"status": status.HTTP_200_OK,"message": "Blog approved"})

@api_view(["POST"])
def charity_reject_blog(request, blog_id):
    user = get_user_from_token(request)
    if not user or not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin"):
        return Response({"error": "Admin privileges required"}, status=status.HTTP_403_FORBIDDEN)

    blog = get_object_or_404(CharityBlog, id=blog_id)
    blog.publish_status = "REJECTED"
    blog.status_change_reason = request.data.get("reason")
    blog.save()
    return Response({"status": status.HTTP_200_OK,"message": "Blog rejected"})

@api_view(["DELETE"])
def charity_delete_blog(request, blog_id):
    user = get_user_from_token(request)
    if not user or not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin"):
        return Response({"error": "Admin privileges required"}, status=status.HTTP_403_FORBIDDEN)

    blog = get_object_or_404(CharityBlog, id=blog_id)
    blog.publish_status = "ARCHIVED"
    blog.featured_blog = False
    blog.save()
    return Response({"status": status.HTTP_200_OK,"message": "Blog archived"})



@api_view(["GET"])
def charity_list_blogs(request):
    user = get_user_from_token(request)
    now = timezone.now()

    # Base: only published blogs with publish_date <= now and not archived
    qs = CharityBlog.objects.filter(publish_status="PUBLISHED", publish_date__lte=now).exclude(publish_status="ARCHIVED")


    profile_filter = request.query_params.get("profile_type")
    if profile_filter:
        profile_type = profile_filter.strip().upper()
        if profile_type == "DONOR":
            qs = CharityBlog.objects.filter(profile_type="DONOR").order_by("-featured_blog", "-publish_date")
        elif profile_type == "CHARITY":
            qs = CharityBlog.objects.filter(profile_type="CHARITY").order_by("-featured_blog", "-publish_date")
        elif profile_type == "BOTH":
            qs = CharityBlog.objects.filter(profile_type="BOTH").order_by("-featured_blog", "-publish_date")
        else:
            qs = CharityBlog.objects.none()
    else:
        qs = CharityBlog.objects.all().order_by("-featured_blog", "-publish_date")

        
    # Audience filtering
    if not user:
        # 🔓 Guest users
        qs = qs.filter(profile_type="BOTH")
    elif user.role == "donor":
        qs = qs.filter(profile_type__in=["DONOR"], blog_type__visible_to_donor=True)

    elif user.role == "charity":
        # Charity: show ONLY CHARITY blogs and BOTH blogs (if visible to charity)
        qs = qs.filter(profile_type__in=["CHARITY"], blog_type__visible_to_charity=True)
    else:
        qs = qs.filter(profile_type__in=["BOTH"])

    qs = qs.order_by("-featured_blog", "-publish_date")

    paginator = PageNumberPagination()
    paginator.page_size = 10
    page = paginator.paginate_queryset(qs, request)
    serializer = CharityBlogListSerializer(page, many=True, context={"request": request})
    return paginator.get_paginated_response({"status": status.HTTP_200_OK, "data": serializer.data})



@api_view(["GET"])
def charity_blog_detail(request, blog_id):
    user = get_user_from_token(request)

    try:
        blog = CharityBlog.objects.get(id=blog_id)
    except CharityBlog.DoesNotExist:
        return Response({"error": "Blog not found"}, status=status.HTTP_404_NOT_FOUND)

    now = timezone.now()
    publish_date = blog.publish_date or now
    is_public = (blog.publish_status == "PUBLISHED" and publish_date <= now)

    # Archived blogs shall not be visible to Charity users under any condition
    if blog.publish_status == "ARCHIVED" and (not user or user.role == "charity"):
        return Response({"error": "Blog not found"}, status=status.HTTP_404_NOT_FOUND)

    # Audience enforcement
    if is_public:
        # Public visibility depends on profile_type and blog_type visibility
        if (not user or user.role == "donor") and blog.profile_type == "CHARITY":
            return Response({"error": "Blog not found"}, status=404)
        if user and user.role == "charity" and blog.profile_type == "DONOR":
            return Response({"error": "Blog not found"}, status=404)
        if (not user or user.role == "donor") and not blog.blog_type.visible_to_donor:
            return Response({"error": "Blog not found"}, status=404)
        if user and user.role == "charity" and not blog.blog_type.visible_to_charity:
            return Response({"error": "Blog not found"}, status=404)
        # Guest users can only view BOTH blogs
        if not user and blog.profile_type != "BOTH":
            return Response({"error": "Blog not found"}, status=404)

    else:
        # Not public: only admin or author can view
        if not user or not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin" or (blog.author and user.id == blog.author.id)):
            return Response({"error": "Blog not found"}, status=404)

    # increment views only for public views
    if is_public:
        blog.view_count += 1
        blog.save(update_fields=["view_count"])

    # Get additional images
    additional_images = CharityBlogAdditionalImage.objects.filter(blog=blog).values_list('additional_image', flat=True)
    
    # Get counts
    total_likes = CharityBlogLike.objects.filter(blog=blog).count()
    total_reports = CharityBlogReport.objects.filter(blog=blog).count()

    response_data = {
        "id": blog.id,
        "title": blog.title,
        "short_description": blog.short_description,
        "main_content": blog.main_content,
        "category_type": {
            "id": blog.category_type.id,
            "name": blog.category_type.category_type_name
        },
        "blog_type": {
            "id": blog.blog_type.id,
            "name": blog.blog_type.blog_type_name
        },
        "profile_type": blog.profile_type,
        "publish_status": blog.publish_status,
        "publish_date": blog.publish_date,
        "featured_blog": blog.featured_blog,
        "cover_image": blog.cover_image.url if blog.cover_image else None,
        "media_attachments": {
            "additional_images": [img for img in additional_images],
            "video_file": blog.video_file.url if blog.video_file else None,
            "video_url": blog.video_url,
            "pdf_attachment": blog.pdf_attachment.url if blog.pdf_attachment else None
        },
        "total_views": blog.view_count,
        "total_likes": total_likes,
        "total_reports": total_reports,
        "created_by": {
            "id": blog.author.id,
            "mobile": blog.author.mobile,
            "role": blog.author.role
        },
        "created_at": blog.created_at,
        "updated_at": blog.updated_at,
        "status_change_reason": blog.status_change_reason
    }

    return Response({"status": status.HTTP_200_OK, "data": response_data}, status=status.HTTP_200_OK)



@api_view(["POST"])
def charity_toggle_like(request, blog_id):
    user = get_user_from_token(request)
    if not user:
        return Response({"error": "Authentication required"}, status=401)

    blog = get_object_or_404(CharityBlog, id=blog_id)

    # 🔒 Validate blog state
    error = validate_blog_action(blog)
    if error:
        return Response({"error": error}, status=400)
    # Only check role vs blog visibility. Don't require profile rows to exist
    if user.role == "donor":
        if blog.profile_type not in ["DONOR", "BOTH"]:
            return Response({"error": "Blog not visible to donors"}, status=403)
    elif user.role == "charity":
        if blog.profile_type not in ["CHARITY", "BOTH"]:
            return Response({"error": "Blog not visible to charities"}, status=403)
    elif user.role == "both":
        # both-role users can like any blog type that is donor/charity/both
        if blog.profile_type not in ["DONOR", "CHARITY", "BOTH"]:
            return Response({"error": "Blog not visible to your profile"}, status=403)
    else:
        return Response({"error": "Invalid user role"}, status=403)

    # Create like tied to authenticated User (BlogLike.user)
    like, created = CharityBlogLike.objects.get_or_create(blog=blog, user=user)

    if not created:
        like.delete()
        return Response({"status": status.HTTP_200_OK, "liked": False, "message": "Blog unliked"}, status=status.HTTP_200_OK)

    return Response({"status": status.HTTP_200_OK,"liked": True, "message": "Blog liked"}, status=status.HTTP_200_OK)



@api_view(["POST"])
def charity_report_blog(request, blog_id):
    user = get_user_from_token(request)
    if not user:
        return Response({"error": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)

    blog = get_object_or_404(CharityBlog, id=blog_id)

    # Check if user already reported this blog
    if CharityBlogReport.objects.filter(blog=blog, user=user).exists():
        return Response({"error": "You have already reported this blog"}, status=status.HTTP_400_BAD_REQUEST)

    # Rate limit: max 5 reports by same user in last 1 hour
    now = timezone.now()
    one_hour_ago = now - timedelta(hours=1)
    recent_reports = CharityBlogReport.objects.filter(user=user, created_at__gte=one_hour_ago).count()
    if recent_reports >= 5:
        return Response({"error": "Rate limit exceeded. Try later."}, status=status.HTTP_429_TOO_MANY_REQUESTS)

    report_reason = request.data.get("report_reason")
    description = request.data.get("description")
    other_reason = request.data.get("other_reason")
    additional_notes = request.data.get("additional_notes", "")

    if not report_reason or not description:
        return Response({"error": "Report reason and description are required"}, status=status.HTTP_400_BAD_REQUEST)

    if report_reason == "OTHER" and not other_reason:
        return Response({"error": "other_reason is required for reason OTHER"}, status=status.HTTP_400_BAD_REQUEST)

    CharityBlogReport.objects.create(
        blog=blog,
        user=user,
        report_reason=report_reason,
        other_reason=other_reason if report_reason == "OTHER" else None,
        additional_notes=description or additional_notes
    )

    return Response({"status": status.HTTP_200_OK,"message": "Report submitted successfully"}, status=status.HTTP_200_OK)
    


#tocheckblogIDs
@api_view(["GET"])
def charity_blog_master_data(request):

    categories = CharityBlogCategoryType.objects.filter(status=True).values(
        "id", "category_type_name"
    )

    blog_types = CharityBlogType.objects.filter(status=True).values(
        "id", "blog_type_name"
    )

    return Response({
        "status": status,
        "category_types": categories,
        "blog_types": blog_types
    })


@api_view(["POST"])
def charity_share_blog(request, blog_id):
    user = get_user_from_token(request)
    if not user:
        return Response({"error": "Authentication required"}, status=401)

    blog = get_object_or_404(CharityBlog, id=blog_id)

    # Disable share for unpublished / archived blogs
    error = validate_blog_action(blog)
    if error:
        return Response({"error": error}, status=400)

    # Visibility enforcement
    if user.role == "donor" and blog.profile_type not in ["DONOR", "BOTH"]:
        return Response({"error": "Blog not visible to donors"}, status=403)

    if user.role == "charity" and blog.profile_type not in ["CHARITY", "BOTH"]:
        return Response({"error": "Blog not visible to charities"}, status=403)

    if user.role == "both" and blog.profile_type not in ["BOTH"]:
        return Response({"error": "Blog not visible to this profile"}, status=403)

    # Save share event (prevent duplicates)
    share, created = CharityBlogShare.objects.get_or_create(
        blog=blog,
        user=user
    )

    if not created:
        return Response(
            {
                "status": status.HTTP_200_OK,
                "shared": False,
                "message": "Blog already shared",
                "share_url": f"https://yourdomain.com/blogs/{blog.id}/"
            },
            status=status.HTTP_200_OK
        )

    return Response(
        {
           "status": status.HTTP_200_OK,
            "shared": True,
            "message": "Blog shared successfully",
            "share_url": f"https://yourdomain.com/blogs/{blog.id}/"
        },
        status=status.HTTP_200_OK
    )







#donorblogs

@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
@authentication_classes([])  # disable DRF auth here; we use custom JWT helper
def donor_create_blog(request):
    # Use form data for multipart requests and authenticate via token
    data = request.POST
    user = get_user_from_token(request)
    if not user:
        return Response({ "status": status.HTTP_401_UNAUTHORIZED,"error": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)

    # Only admin/staff/superuser may create blogs
    if not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin"):
        return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Admin privileges required to create blogs"}, status=status.HTTP_403_FORBIDDEN)

    # ---- Required Fields ----
    required_fields = [
        "title",
        "short_description",
        "main_content",
        "category_type",
        "blog_type",
        "profile_type",
        "publish_status",
        "cover_image"
    ]

    for field in required_fields:
        if field == "cover_image":
            if "cover_image" not in request.FILES:
                return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": f"{field} is required"}, status=status.HTTP_400_BAD_REQUEST)
            continue
        if field not in data:
            return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": f"{field} is required"}, status=status.HTTP_400_BAD_REQUEST)

    # ---- Publish Status validation ----
    publish_status = data.get("publish_status")
    if publish_status not in ["DRAFT", "PUBLISHED", "ARCHIVED"]:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "Invalid publish status. Choose from DRAFT, PUBLISHED, ARCHIVED"}, status=status.HTTP_400_BAD_REQUEST)

    # ---- Publish Date validation (mandatory if status = PUBLISHED) ----
    publish_date = data.get("publish_date")
    if publish_status == "PUBLISHED" and not publish_date:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "Publish date is mandatory when status is PUBLISHED"}, status=status.HTTP_400_BAD_REQUEST)

    # ---- Schedule Publish validation ----
    schedule_publish = str(data.get("schedule_publish", "false")).lower() in ["true", "1", "yes"]
    if schedule_publish:
        if not publish_date:
            return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "Publish date required for scheduled publish"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            # Ensure publish_date is in future if scheduled
            if isinstance(publish_date, str):
                pub_dt = datetime.fromisoformat(publish_date.replace('Z', '+00:00'))
            else:
                pub_dt = publish_date
            if pub_dt <= timezone.now():
                return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "Scheduled publish date must be in the future"}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": f"Invalid publish date format: {str(e)}"}, status=status.HTTP_400_BAD_REQUEST)

    # ---- Featured Blog validation (allowed only if status = PUBLISHED) ----
    featured_blog = str(data.get("featured_blog", "false")).lower() in ["true", "1", "yes"]
    if featured_blog and publish_status != "PUBLISHED":
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "Only published blogs can be featured"}, status=status.HTTP_400_BAD_REQUEST)

    # ---- Prepare file fields ----
    cover_image_file = request.FILES.get("cover_image")
    video_file_obj = request.FILES.get("video_file")
    pdf_file_obj = request.FILES.get("pdf_attachment")

    # ---- Validate foreign keys: category_type and blog_type ----
    try:
        category = DonorBlogCategoryType.objects.get(id=data.get("category_type"))
    except Exception:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "Invalid category_type provided"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        blog_type = DonorBlogType.objects.get(id=data.get("blog_type"))
    except Exception:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "Invalid blog_type provided"}, status=status.HTTP_400_BAD_REQUEST)

    blog = DonorBlog.objects.create(
        title=data["title"],
        short_description=data["short_description"],
        main_content=data["main_content"],
        category_type=category,
        blog_type=blog_type,
        profile_type=data["profile_type"],
        cover_image=cover_image_file,
        video_file=video_file_obj,
        video_url=data.get("video_url"),
        pdf_attachment=pdf_file_obj,
        publish_status=publish_status,
        publish_date=publish_date,
        schedule_publish=schedule_publish,
        featured_blog=featured_blog,
        status_change_reason=data.get("status_change_reason"),
        author=user  # Admin user who is creating the blog
    )

    # ---- Additional Images ----
    images = request.FILES.getlist("additional_images")
    for img in images:
        DonorBlogAdditionalImage.objects.create(blog=blog, additional_image=img)

    return Response({"status": status,"message": "Blog created successfully", "blog_id": blog.id}, status=status.HTTP_201_CREATED)

@api_view(["GET"])
def donor_review_blog_list(request):
    user = get_user_from_token(request)
    if not user or not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin"):
        return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Admin privileges required"}, status=status.HTTP_403_FORBIDDEN)

    qs = DonorBlog.objects.all().order_by("-created_at")

    # Build detailed response for each blog
    blogs_data = []
    for blog in qs:
        additional_images = DonorBlogAdditionalImage.objects.filter(blog=blog).values_list('additional_image', flat=True)
        total_likes = DonorBlogLike.objects.filter(blog=blog).count()
        total_reports = DonorBlogReport.objects.filter(blog=blog).count()

        blog_detail = {
            "id": blog.id,
            "title": blog.title,
            "short_description": blog.short_description,
            "main_content": blog.main_content,
            "category_type": {
                "id": blog.category_type.id,
                "name": blog.category_type.category_type_name
            },
            "blog_type": {
                "id": blog.blog_type.id,
                "name": blog.blog_type.blog_type_name
            },
            "profile_type": blog.profile_type,
            "publish_status": blog.publish_status,
            "publish_date": blog.publish_date,
            "featured_blog": blog.featured_blog,
            "cover_image": blog.cover_image.url if blog.cover_image else None,
            "media_attachments": {
                "additional_images": [img for img in additional_images],
                "video_file": blog.video_file.url if blog.video_file else None,
                "video_url": blog.video_url,
                "pdf_attachment": blog.pdf_attachment.url if blog.pdf_attachment else None
            },
            "total_views": blog.view_count,
            "total_likes": total_likes,
            "total_reports": total_reports,
            "created_by": {
                "id": blog.author.id,
                "mobile": blog.author.mobile,
                "role": blog.author.role
            },
            "created_at": blog.created_at,
            "updated_at": blog.updated_at,
            "status_change_reason": blog.status_change_reason
        }
        blogs_data.append(blog_detail)

    return Response({"status": status.HTTP_200_OK, "data": blogs_data})

@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
def donor_edit_blog(request, blog_id):
    user = get_user_from_token(request)
    if not user or not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin"):
        return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Admin privileges required to edit blogs"}, status=status.HTTP_403_FORBIDDEN)

    blog = get_object_or_404(DonorBlog, id=blog_id)

    # Handle file uploads for cover image
    data = request.POST.dict() if hasattr(request, 'POST') else request.data
    
    # Convert string booleans to actual booleans
    if "featured_blog" in data:
        data["featured_blog"] = data["featured_blog"].lower() in ["true", "1", "yes"]
    
    if "cover_image" in request.FILES:
        data["cover_image"] = request.FILES["cover_image"]
    if "video_file" in request.FILES:
        data["video_file"] = request.FILES["video_file"]
    if "pdf_attachment" in request.FILES:
        data["pdf_attachment"] = request.FILES["pdf_attachment"]

    serializer = DonorBlogDetailSerializer(
        blog,
        data=data,
        partial=True
    )

    if serializer.is_valid():
        # Manually handle featured_blog boolean conversion
        if "featured_blog" in data:
            blog.featured_blog = data["featured_blog"] in [True, "true", "1", "yes", True]
        
        updated_blog = serializer.save()
        
        # Ensure featured_blog is set
        if "featured_blog" in data:
            updated_blog.featured_blog = data["featured_blog"] in [True, "true", "1", "yes", True]
            updated_blog.save()
        
        # ---- Handle Additional Images ----
        # If new additional_images provided, replace existing ones
        if "additional_images" in request.FILES or "clear_additional_images" in data:
            # Clear existing additional images
            DonorBlogAdditionalImage.objects.filter(blog=updated_blog).delete()
            # Add new ones
            images = request.FILES.getlist("additional_images")
            for img in images:
                DonorBlogAdditionalImage.objects.create(blog=updated_blog, additional_image=img)
        
        # Return full detail response
        additional_images = DonorBlogAdditionalImage.objects.filter(blog=updated_blog).values_list('additional_image', flat=True)
        total_likes = DonorBlogLike.objects.filter(blog=updated_blog).count()
        total_reports = DonorBlogReport.objects.filter(blog=updated_blog).count()

        response_data = {
            "id": updated_blog.id,
            "title": updated_blog.title,
            "short_description": updated_blog.short_description,
            "main_content": updated_blog.main_content,
            "category_type": {
                "id": updated_blog.category_type.id,
                "name": updated_blog.category_type.category_type_name
            },
            "blog_type": {
                "id": updated_blog.blog_type.id,
                "name": updated_blog.blog_type.blog_type_name
            },
            "profile_type": updated_blog.profile_type,
            "publish_status": updated_blog.publish_status,
            "publish_date": updated_blog.publish_date,
            "featured_blog": updated_blog.featured_blog,
            "cover_image": updated_blog.cover_image.url if updated_blog.cover_image else None,
            "media_attachments": {
                "additional_images": [img for img in additional_images],
                "video_file": updated_blog.video_file.url if updated_blog.video_file else None,
                "video_url": updated_blog.video_url,
                "pdf_attachment": updated_blog.pdf_attachment.url if updated_blog.pdf_attachment else None
            },
            "total_views": updated_blog.view_count,
            "total_likes": total_likes,
            "total_reports": total_reports,
            "created_by": {
                "id": updated_blog.author.id,
                "mobile": updated_blog.author.mobile,
                "role": updated_blog.author.role
            },
            "created_at": updated_blog.created_at,
            "updated_at": updated_blog.updated_at,
            "status_change_reason": updated_blog.status_change_reason,
            "message": "Blog updated successfully"
        }
        
        return Response({"status": status.HTTP_200_OK, "data": response_data}, status=status.HTTP_200_OK)

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["POST"])
def donor_approve_blog(request, blog_id):
    user = get_user_from_token(request)
    if not user or not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin"):
        return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Admin privileges required"}, status=status.HTTP_403_FORBIDDEN)

    blog = get_object_or_404(DonorBlog, id=blog_id)
    blog.publish_status = "PUBLISHED"
    blog.status_change_reason = request.data.get("reason") or blog.status_change_reason
    blog.save()
    return Response({"status": status.HTTP_200_OK,"message": "Blog approved"})

@api_view(["POST"])
def donor_reject_blog(request, blog_id):
    user = get_user_from_token(request)
    if not user or not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin"):
        return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Admin privileges required"}, status=status.HTTP_403_FORBIDDEN)

    blog = get_object_or_404(DonorBlog, id=blog_id)
    blog.publish_status = "REJECTED"
    blog.status_change_reason = request.data.get("reason")
    blog.save()
    return Response({"status": status.HTTP_200_OK,"message": "Blog rejected"})

@api_view(["DELETE"])
def donor_delete_blog(request, blog_id):
    user = get_user_from_token(request)
    if not user or not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin"):
        return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Admin privileges required"}, status=status.HTTP_403_FORBIDDEN)

    blog = get_object_or_404(DonorBlog, id=blog_id)
    blog.publish_status = "ARCHIVED"
    blog.featured_blog = False
    blog.save()
    return Response({"status": status.HTTP_200_OK,"message": "Blog archived"})



@api_view(["GET"])
def donor_list_blogs(request):
    user = get_user_from_token(request)
    now = timezone.now()

    # Base: only published blogs with publish_date <= now and not archived
    qs = DonorBlog.objects.filter(publish_status="PUBLISHED", publish_date__lte=now).exclude(publish_status="ARCHIVED")


    profile_filter = request.query_params.get("profile_type")
    if profile_filter:
        profile_type = profile_filter.strip().upper()
        if profile_type == "DONOR":
            qs = DonorBlog.objects.filter(profile_type="DONOR").order_by("-featured_blog", "-publish_date")
        elif profile_type == "CHARITY":
            qs = DonorBlog.objects.filter(profile_type="CHARITY").order_by("-featured_blog", "-publish_date")
        elif profile_type == "BOTH":
            qs = DonorBlog.objects.filter(profile_type="BOTH").order_by("-featured_blog", "-publish_date")
        else:
            qs = DonorBlog.objects.none()
    else:
        qs = DonorBlog.objects.all().order_by("-featured_blog", "-publish_date")

        
    # Audience filtering
    if not user:
        # 🔓 Guest users
        qs = qs.filter(profile_type="BOTH")
    elif user.role == "donor":
        qs = qs.filter(profile_type__in=["DONOR"], blog_type__visible_to_donor=True)

    elif user.role == "charity":
        # Charity: show ONLY CHARITY blogs and BOTH blogs (if visible to charity)
        qs = qs.filter(profile_type__in=["CHARITY"], blog_type__visible_to_charity=True)
    else:
        qs = qs.filter(profile_type__in=["BOTH"])

    qs = qs.order_by("-featured_blog", "-publish_date")

    paginator = PageNumberPagination()
    paginator.page_size = 10
    page = paginator.paginate_queryset(qs, request)
    serializer = DonorBlogListSerializer(page, many=True, context={"request": request})
    return paginator.get_paginated_response({"status": status.HTTP_200_OK, "data": serializer.data})



@api_view(["GET"])
def donor_blog_detail(request, blog_id):
    user = get_user_from_token(request)

    try:
        blog = DonorBlog.objects.get(id=blog_id)
    except DonorBlog.DoesNotExist:
        return Response({ "status": status.HTTP_404_NOT_FOUND,"error": "Blog not found"}, status=status.HTTP_404_NOT_FOUND)

    now = timezone.now()
    publish_date = blog.publish_date or now
    is_public = (blog.publish_status == "PUBLISHED" and publish_date <= now)

    # Archived blogs shall not be visible to Charity users under any condition
    if blog.publish_status == "ARCHIVED" and (not user or user.role == "charity"):
        return Response({ "status": status.HTTP_404_NOT_FOUND,"error": "Blog not found"}, status=status.HTTP_404_NOT_FOUND)

    # Audience enforcement
    if is_public:
        # Public visibility depends on profile_type and blog_type visibility
        if (not user or user.role == "donor") and blog.profile_type == "CHARITY":
            return Response({ "status": status.HTTP_404_NOT_FOUND,"error": "Blog not found"}, status=status.HTTP_404_NOT_FOUND)
        if user and user.role == "charity" and blog.profile_type == "DONOR":
            return Response({ "status": status.HTTP_404_NOT_FOUND,"error": "Blog not found"}, status=status.HTTP_404_NOT_FOUND)
        if (not user or user.role == "donor") and not blog.blog_type.visible_to_donor:
            return Response({ "status": status.HTTP_404_NOT_FOUND,"error": "Blog not found"}, status=status.HTTP_404_NOT_FOUND)
        if user and user.role == "charity" and not blog.blog_type.visible_to_charity:
            return Response({ "status": status.HTTP_404_NOT_FOUND,"error": "Blog not found"}, status=status.HTTP_404_NOT_FOUND)
        # Guest users can only view BOTH blogs
        if not user and blog.profile_type != "BOTH":
            return Response({ "status": status.HTTP_404_NOT_FOUND,"error": "Blog not found"}, status=status.HTTP_404_NOT_FOUND)

    else:
        # Not public: only admin or author can view
        if not user or not (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False) or getattr(user, "role", None) == "admin" or (blog.author and user.id == blog.author.id)):
            return Response({ "status": status.HTTP_404_NOT_FOUND,"error": "Blog not found"}, status=status.HTTP_404_NOT_FOUND)

    # increment views only for public views
    if is_public:
        blog.view_count += 1
        blog.save(update_fields=["view_count"])

    # Get additional images
    additional_images = DonorBlogAdditionalImage.objects.filter(blog=blog).values_list('additional_image', flat=True)
    
    # Get counts
    total_likes = DonorBlogLike.objects.filter(blog=blog).count()
    total_reports = DonorBlogReport.objects.filter(blog=blog).count()

    response_data = {
        "id": blog.id,
        "title": blog.title,
        "short_description": blog.short_description,
        "main_content": blog.main_content,
        "category_type": {
            "id": blog.category_type.id,
            "name": blog.category_type.category_type_name
        },
        "blog_type": {
            "id": blog.blog_type.id,
            "name": blog.blog_type.blog_type_name
        },
        "profile_type": blog.profile_type,
        "publish_status": blog.publish_status,
        "publish_date": blog.publish_date,
        "featured_blog": blog.featured_blog,
        "cover_image": blog.cover_image.url if blog.cover_image else None,
        "media_attachments": {
            "additional_images": [img for img in additional_images],
            "video_file": blog.video_file.url if blog.video_file else None,
            "video_url": blog.video_url,
            "pdf_attachment": blog.pdf_attachment.url if blog.pdf_attachment else None
        },
        "total_views": blog.view_count,
        "total_likes": total_likes,
        "total_reports": total_reports,
        "created_by": {
            "id": blog.author.id,
            "mobile": blog.author.mobile,
            "role": blog.author.role
        },
        "created_at": blog.created_at,
        "updated_at": blog.updated_at,
        "status_change_reason": blog.status_change_reason
    }

    return Response({"status": status.HTTP_200_OK, "data": response_data}, status=status.HTTP_200_OK)



@api_view(["POST"])
def donor_toggle_like(request, blog_id):
    user = get_user_from_token(request)
    if not user:
        return Response({ "status": status.HTTP_401_UNAUTHORIZED,"error": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)

    blog = get_object_or_404(DonorBlog, id=blog_id)

    # 🔒 Validate blog state
    error = validate_blog_action(blog)
    if error:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": error}, status=400)
    # Only check role vs blog visibility. Don't require profile rows to exist
    if user.role == "donor":
        if blog.profile_type not in ["DONOR", "BOTH"]:
            return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Blog not visible to donors"}, status=403)
    elif user.role == "charity":
        if blog.profile_type not in ["CHARITY", "BOTH"]:
            return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Blog not visible to charities"}, status=403)
    elif user.role == "both":
        # both-role users can like any blog type that is donor/charity/both
        if blog.profile_type not in ["DONOR", "CHARITY", "BOTH"]:
            return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Blog not visible to your profile"}, status=403)
    else:
        return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Invalid user role"}, status=403)

    # Create like tied to authenticated User (BlogLike.user)
    like, created = DonorBlogLike.objects.get_or_create(blog=blog, user=user)

    if not created:
        like.delete()
        return Response({"status": status.HTTP_200_OK, "liked": False, "message": "Blog unliked"}, status=status.HTTP_200_OK)

    return Response({"status": status.HTTP_200_OK,"liked": True, "message": "Blog liked"}, status=status.HTTP_200_OK)



@api_view(["POST"])
def donor_report_blog(request, blog_id):
    user = get_user_from_token(request)
    if not user:
        return Response({ "status": status.HTTP_401_UNAUTHORIZED,"error": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)

    blog = get_object_or_404(DonorBlog, id=blog_id)

    # Check if user already reported this blog
    if DonorBlogReport.objects.filter(blog=blog, user=user).exists():
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "You have already reported this blog"}, status=status.HTTP_400_BAD_REQUEST)

    # Rate limit: max 5 reports by same user in last 1 hour
    now = timezone.now()
    one_hour_ago = now - timedelta(hours=1)
    recent_reports = DonorBlogReport.objects.filter(user=user, created_at__gte=one_hour_ago).count()
    if recent_reports >= 5:
        return Response({ "status": status.HTTP_429_TOO_MANY_REQUESTS,"error": "Rate limit exceeded. Try later."}, status=status.HTTP_429_TOO_MANY_REQUESTS)

    report_reason = request.data.get("report_reason")
    description = request.data.get("description")
    other_reason = request.data.get("other_reason")
    additional_notes = request.data.get("additional_notes", "")

    if not report_reason or not description:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "Report reason and description are required"}, status=status.HTTP_400_BAD_REQUEST)

    if report_reason == "OTHER" and not other_reason:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "other_reason is required for reason OTHER"}, status=status.HTTP_400_BAD_REQUEST)

    DonorBlogReport.objects.create(
        blog=blog,
        user=user,
        report_reason=report_reason,
        other_reason=other_reason if report_reason == "OTHER" else None,
        additional_notes=description or additional_notes
    )

    return Response({ "status": status.HTTP_200_OK,"message": "Report submitted successfully"}, status=status.HTTP_200_OK)
    


#tocheckblogIDs
@api_view(["GET"])
def donor_blog_master_data(request):

    categories = DonorBlogCategoryType.objects.filter(status=True).values(
        "id", "category_type_name"
    )

    blog_types = DonorBlogType.objects.filter(status=True).values(
        "id", "blog_type_name"
    )

    return Response({
        "status": status.HTTP_200_OK,
        "category_types": categories,
        "blog_types": blog_types
    })


@api_view(["POST"])
def donor_share_blog(request, blog_id):
    user = get_user_from_token(request)
    if not user:
        return Response({ "status": status.HTTP_401_UNAUTHORIZED,"error": "Authentication required"}, status=status.HTTP_401_UNAUTHORIZED)

    blog = get_object_or_404(DonorBlog, id=blog_id)

    # Disable share for unpublished / archived blogs
    error = validate_blog_action(blog)
    if error:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": error}, status=400)

    # Visibility enforcement
    if user.role == "donor" and blog.profile_type not in ["DONOR", "BOTH"]:
        return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Blog not visible to donors"}, status=403)

    if user.role == "charity" and blog.profile_type not in ["CHARITY", "BOTH"]:
        return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Blog not visible to charities"}, status=403)

    if user.role == "both" and blog.profile_type not in ["BOTH"]:
        return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Blog not visible to this profile"}, status=403)

    # Save share event (prevent duplicates)
    share, created = DonorBlogShare.objects.get_or_create(
        blog=blog,
        user=user
    )

    if not created:
        return Response(
            {
                "status": status.HTTP_200_OK,
                "shared": False,
                "message": "Blog already shared",
                "share_url": f"https://yourdomain.com/blogs/{blog.id}/"
            },
            status=status.HTTP_200_OK
        )

    return Response(
        {
            "status": status.HTTP_200_OK,
            "shared": True,
            "message": "Blog shared successfully",
            "share_url": f"https://yourdomain.com/blogs/{blog.id}/"
        },
        status=status.HTTP_200_OK
    )

#bothprofileblogs
def guest_both_blog_list(request):
    if request.method != "GET":
        return JsonResponse({ "status": status.HTTP_405_METHOD_NOT_ALLOWED,"detail": "Method not allowed"}, status=405)

    now = timezone.now()

    donor_blogs = DonorBlog.objects.filter(
        profile_type="BOTH",
        publish_status="PUBLISHED",
        publish_date__lte=now
    )

    charity_blogs = CharityBlog.objects.filter(
        profile_type="BOTH",
        publish_status="PUBLISHED",
        publish_date__lte=now
    )

    donor_data = DonorBlogDetailSerializer(donor_blogs, many=True).data
    charity_data = CharityBlogDetailSerializer(charity_blogs, many=True).data

    combined = sorted(
        donor_data + charity_data,
        key=lambda x: x.get("publish_date"),
        reverse=True
    )

    return JsonResponse({"status": status.HTTP_200_OK, "data": combined}, safe=False, status=200)




#donor-stories
@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
def donor_create_story(request):
    user = get_user_from_token(request)
    if not user:
        return Response({ "status": status.HTTP_401_UNAUTHORIZED,"error": "Authentication required"}, status=401)

    # Allow story creation if the user has a donor role OR already has a DonorProfile
    has_profile = DonorProfile.objects.filter(
        models.Q(user=user) | models.Q(user__mobile=getattr(user, 'mobile', None))
    ).exists()
    if user.role != "donor" and not has_profile:
        return Response({ "status": status.HTTP_401_UNAUTHORIZED,"error": "Authentication required"}, status=401)

    # 🔒 Check if previous story is still pending
    if DonorStory.objects.filter(author=user, status="Pending").exists():
        return Response(
            { "status": status.HTTP_400_BAD_REQUEST,"error": "Your previous story is under review. Please wait."},
            status=400
        )

    # ✅ Validate mandatory fields
    story_title = request.data.get("story_title")
    full_description = request.data.get("full_description")
    story_type = request.data.get("story_type")
    donation_type = request.data.get("donation_type")
    uploaded_image = request.FILES.get("uploaded_image")
    consent = request.data.get("feature_story_consent")  # Checkbox field

    mandatory_fields = [story_title, full_description, story_type, donation_type, uploaded_image, consent]

    if not all(mandatory_fields):
        return Response(
            { "status": status.HTTP_400_BAD_REQUEST,"error": "Please complete all required fields to submit."},
            status=400
        )

    # 🔒 Check consent
    if consent != "Yes":
        return Response(
            { "status": status.HTTP_400_BAD_REQUEST,"error": "Please agree to allow Lokarth to feature this story publicly."},
            status=400
        )

    # Optional: validate content length
    error = validate_story_content(story_title, full_description)
    if error:
        return Response({"error": error}, status=400)

    # Create the story
    story = DonorStory.objects.create(
        story_title=story_title,
        full_description=full_description,
        story_type=story_type,
        donation_type=donation_type,
        uploaded_image=uploaded_image,
        author=user,
        submitted_by="Donor",
        status="Pending",
        publish_this_story=False  # initially False until admin approves
    )

    send_notification_sms(
            user.mobile,
            "Your story has been submitted and is under review for approval."
        )

    return Response({
        "status": status.HTTP_200_OK,
        "message": "Your story has been submitted and is under review.",
        "story_id": story.story_id
    }, status=status.HTTP_200_OK)

@api_view(["GET"])
def donor_my_stories(request):
    user = get_user_from_token(request)
    if not user or user.role != "donor":
        return Response({"status": status.HTTP_401_UNAUTHORIZED, "error": "Authentication required"}, status=401)

    stories = DonorStory.objects.filter(author=user, is_deleted=False)

    return Response({
        "data": [{
            "status": status.HTTP_200_OK,
            "story_id": s.story_id,
            "story_title": s.story_title,
            "status": s.status,
            "rejection_reason": s.rejection_reason
        } for s in stories]
    })


@api_view(["GET"])
def charity_my_stories(request):
    user = get_user_from_token(request)

    if not user or user.role != "charity":
        return Response({ "status": status.HTTP_401_UNAUTHORIZED,"error": "Authentication required"}, status=401)

    # Return stories created by this charity that are either:
    #  - approved and published, or
    #  - rejected (so the author can see rejection reasons)
    stories = CharityStory.objects.filter(author=user).filter(
        Q(status="APPROVED", is_published=True) | Q(status__iexact="REJECTED")
    )

    return Response({
        "data": [{
            "status": status.HTTP_200_OK,
            "story_id": s.story_id,
            "story_title": s.story_title,
            "status": s.status,
            "rejection_reason": s.rejection_reason
        } for s in stories]
    })

@api_view(["GET"])
def donor_story_list(request):
    tab = request.query_params.get("tab", "All")
    user = get_user_from_token(request)
    if not user:
        return Response({"status": status.HTTP_401_UNAUTHORIZED, "error": "Authentication required"}, status=401)

    qs = DonorStory.objects.filter(
        status="Approved",
        publish_this_story=True,
        is_deleted=False
    )

    if tab == "Community":
        qs = qs.exclude(author=user)

    if tab == "My Stories":
        qs = DonorStory.objects.filter(author=user)

    return Response({"status": status.HTTP_200_OK,"data": qs.values()})





@api_view(["GET", "POST"])
def admin_donor_story_index(request):

    qs = DonorStory.objects.filter(is_deleted=False).order_by("-submitted_on")

    # allow params from GET query or POST body
    def _get_param(k):
        return request.GET.get(k) if request.method == "GET" else request.data.get(k)

    def _get_list_param(k):
        if request.method == "GET":
            return request.GET.getlist(k)
        v = request.data.get(k)
        if v is None:
            return []
        if isinstance(v, (list, tuple)):
            return list(v)
        return [v]

    # --------------------------------------------------
    # STATUS (optional – only apply when provided)
    # --------------------------------------------------
    status_val = _get_param("status")
    if status_val:
        qs = qs.filter(status__iexact=status_val)

    # --------------------------------------------------
    # STORY ID (exact filter from UI)
    # --------------------------------------------------
    story_id = _get_param("story_id")
    if story_id:
        qs = qs.filter(story_id__icontains=story_id)

    # --------------------------------------------------
    # STORY TYPE (if applicable to DonorStory)
    # NGO / Trust (remove if model doesn't have this field)
    # --------------------------------------------------
    story_types = _get_list_param("story_type")
    if story_types:
        q_obj = Q()
        for v in story_types:
            q_obj |= Q(story_type__iexact=v)
        qs = qs.filter(q_obj)

    # --------------------------------------------------
    # DONATION TYPE (Event / Updates / In Progress)
    # --------------------------------------------------
    donation_types = _get_list_param("donation_type")
    if donation_types:
        q_obj = Q()
        for v in donation_types:
            q_obj |= Q(donation_type__iexact=v)
        qs = qs.filter(q_obj)

    # --------------------------------------------------
    # PROFILE TYPE (Donor / Charity / Both)
    # --------------------------------------------------
    profile_types = _get_list_param("profile_type")
    if profile_types:
        q_obj = Q()
        for v in profile_types:
            q_obj |= Q(profile_type__iexact=v)
        qs = qs.filter(q_obj)

    # --------------------------------------------------
    # SUBMITTED BY (Donor / Admin etc.)
    # --------------------------------------------------
    submitted_by = _get_param("submitted_by")
    if submitted_by:
        qs = qs.filter(submitted_by__iexact=submitted_by)

    # --------------------------------------------------
    # DURATION FILTERS
    # --------------------------------------------------
    duration = _get_param("duration")
    now = timezone.now()

    if duration == "today":
        qs = qs.filter(submitted_on__date=now.date())

    elif duration == "yesterday":
        qs = qs.filter(submitted_on__date=(now - timedelta(days=1)).date())

    elif duration == "this_week":
        qs = qs.filter(submitted_on__gte=now - timedelta(days=7))

    elif duration == "this_month":
        qs = qs.filter(submitted_on__gte=now.replace(day=1))

    # --------------------------------------------------
    # CUSTOM DATE RANGE (From / To)
    # --------------------------------------------------
    from_date = _get_param("from")
    to_date = _get_param("to")

    if from_date:
        try:
            f = datetime.fromisoformat(from_date)
            qs = qs.filter(submitted_on__gte=f)
        except Exception:
            pass

    if to_date:
        try:
            t = datetime.fromisoformat(to_date)
            if len(to_date) == 10:  # YYYY-MM-DD
                t = t.replace(hour=23, minute=59, second=59)
            qs = qs.filter(submitted_on__lte=t)
        except Exception:
            pass

    # --------------------------------------------------
    # GENERAL SEARCH (Title)
    # --------------------------------------------------
    search = _get_param("search")
    if search:
        qs = qs.filter(
            Q(story_title__icontains=search) |
            Q(story_id__icontains=search)
        )

    # --------------------------------------------------
    # RESPONSE
    # --------------------------------------------------
    return Response({
        "status": status.HTTP_200_OK,
        "data": list(qs.values())
    })


@api_view(["POST"])
def admin_donor_approve_story(request, story_id):
    user = get_user_from_token(request)

    if not user or user.role != "charity":
        return Response({ "status": status.HTTP_401_UNAUTHORIZED,"error": "Authentication required"}, status=401)
    story = get_object_or_404(DonorStory, story_id=story_id)
    story.status = "Approved"
    # Auto-publish when admin approves so it shows up in public lists
    story.publish_this_story = True
    story.save()
    send_notification_sms(
            user.mobile,
            "Your story has been approved and is now live."
        )
    return Response({"status": status.HTTP_200_OK,"message": "Story approved and published"})

@api_view(["POST"])
def admin_donor_reject_story(request, story_id):
    story = get_object_or_404(DonorStory, story_id=story_id)
    reason = request.data.get("rejection_reason") or request.data.get("reason")
    if not reason:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "Rejection reason is required"}, status=400)

    story.status = "Rejected"
    story.rejection_reason = reason
    story.save(update_fields=["status", "rejection_reason"])
    return Response({ "status": status.HTTP_200_OK, "message": "Story rejected"})

@api_view(["POST"])
def admin_donor_publish_story(request, story_id):
    user = get_user_from_token(request)
    if not user or not user.is_staff:
        return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Admin only"}, status=403)

    story = get_object_or_404(DonorStory, story_id=story_id)

    # Accept multiple possible keys for backward compatibility
    publish_val = (
        request.data.get("publish")
        if request.data.get("publish") is not None
        else request.data.get("publish_this_story")
        if request.data.get("publish_this_story") is not None
        else request.data.get("is_published")
    )
    # Require explicit publish value
    if publish_val is None:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "publish_this_story is required"}, status=400)

    publish = str(publish_val).lower() in ("yes", "true", "1")

    story.publish_this_story = publish
    story.save(update_fields=["publish_this_story"])

    return Response({
        "status": status.HTTP_200_OK,
        "published": story.publish_this_story,
        "message": "Publish status updated"
    })



@api_view(["GET"])
def donor_story_detail(request, story_id):

    user = get_user_from_token(request)
    if not user:
        return Response({"status": status.HTTP_401_UNAUTHORIZED, "error": "Authentication required"}, status=401)

    story = get_object_or_404(
        DonorStory,
        story_id=story_id,
        is_deleted=False
    )

    # --------------------------------------------------
    # VISIBILITY RULES
    # --------------------------------------------------
    if story.status.upper() != "APPROVED" or not story.publish_this_story:
        if not user or user != story.author:
            return Response({ "status": status.HTTP_404_NOT_FOUND,"error": "Story not found"}, status=404)

    # --------------------------------------------------
    # INCREMENT VIEW COUNT
    # --------------------------------------------------
    DonorStory.objects.filter(id=story.id).update(
        view_count=F("view_count") + 1
    )

    story.refresh_from_db(fields=["view_count"])

    # --------------------------------------------------
    # RESPONSE (UI-ALIGNED)
    # --------------------------------------------------
    return Response({
        "status": status.HTTP_200_OK,

        # 🔹 Story Information
        "story_information": {
            "story_id": story.story_id,
            "story_title": story.story_title,
            "story_type": story.story_type,
            "donation_type": story.donation_type,
            "submitted_on": story.created_at,
            "current_status": story.status
        },

        # 🔹 Story Content
        "story_content": {
            "full_description": story.full_description,
            "uploaded_image": (
                request.build_absolute_uri(story.image.url)
                if getattr(story, "image", None)
                else None
            ),
            "media": (
                request.build_absolute_uri(story.media.url)
                if getattr(story, "media", None)
                else None
            )
        },

        # Optional (nice to have)
        "view_count": story.view_count
    })



@api_view(["POST"])
def admin_donor_edit_story(request, story_id):
    story = get_object_or_404(DonorStory, story_id=story_id)

    for field in [
        "story_title",
        "full_description",
        "story_type",
        "donation_type"
    ]:
        if field in request.data:
            setattr(story, field, request.data[field])

    story.save()
    return Response({"status": status.HTTP_200_OK,"message": "Story updated successfully"})


@api_view(["POST"])
def donor_toggle_story_like(request, story_id):
    user = get_user_from_token(request)
    if not user:
        return Response({ "status": status.HTTP_401_UNAUTHORIZED,"error": "Authentication required"}, status=401)

    story = get_object_or_404(DonorStory, story_id=story_id)

    like, created = DonorStoryLike.objects.get_or_create(
        story=story,
        user=user
    )

    if not created:
        like.delete()
        return Response({"status": status.HTTP_200_OK, "liked": False})

    return Response({"status": status.HTTP_200_OK, "liked": True})


@api_view(["POST"])
def donor_story_report(request, story_id):
    user = get_user_from_token(request)
    if not user:
        return Response({"status": status.HTTP_401_UNAUTHORIZED, "error": "Authentication required"}, status=401)

    story = get_object_or_404(DonorStory, story_id=story_id)

    report_reason = request.data.get("report_reason") or request.data.get("reason")
    description = request.data.get("description") or request.data.get("details")

    if not report_reason or not description:
        return Response({"status": status.HTTP_400_BAD_REQUEST, "error": "report_reason and description are required"}, status=400)

    if DonorStoryReport.objects.filter(story=story, user=user).exists():
        return Response({"status": status.HTTP_400_BAD_REQUEST, "error": "Already reported"}, status=400)

    DonorStoryReport.objects.create(
        story=story,
        user=user,
        report_reason=report_reason,
        description=description
    )

    return Response({"status": status.HTTP_200_OK, "message": "Report submitted"})



@api_view(["POST"])
def donor_share_story(request, story_id):

    user = get_user_from_token(request)
    if not user:
        return Response({ "status": status.HTTP_401_UNAUTHORIZED,"error": "Authentication required"}, status=401)

    # Only allow sharing approved & published donor stories
    story = get_object_or_404(
        DonorStory,
        story_id=story_id,
        publish_this_story=True
    )

    # Ensure story is approved
    if getattr(story, "status", "").upper() != "APPROVED":
        return Response({"error": "Story not found"}, status=404)

    share, created = DonorStoryShare.objects.get_or_create(
        story=story,
        user=user
    )

    if not created:
        return Response({
            "status": status.HTTP_200_OK,
            "shared": False,
            "message": "Story already shared",
            "share_url": f"https://yourdomain.com/donor-stories/{story.story_id}"
        })

    return Response({
        "status": status.HTTP_200_OK,
        "shared": True,
        "message": "Story shared successfully",
        "share_url": f"https://yourdomain.com/donor-stories/{story.story_id}"
    })








#Charity-Stories
@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
def charity_create_story(request):
    user = get_user_from_token(request)

    if not user or user.role != "charity":
        return Response({ "status": status.HTTP_401_UNAUTHORIZED,"error": "Authentication required"}, status=401)


    
    # 🔒 Pending story check
    if CharityStory.objects.filter(author=user, status="PENDING").exists():
        return Response(
            { "status": status.HTTP_400_BAD_REQUEST,"error": "Your previous story is under review. Please wait."},
            status=400
        )

    

    # ---- Required fields ----
    required_fields = [
        "story_title",
        "full_description",
        "story_type",
        "donation_type",
        "story_author_name",
        "uploaded_image",
        "feature_story_consent"
    ]

    

    for field in required_fields:
        if not request.data.get(field):
            return Response(
                {"error": f"{field.replace('_', ' ').title()} is required"},
                status=400
            )

    # ---- Feature consent ----
    if str(request.data.get("feature_story_consent")).lower() not in ["true", "1", "yes"]:
        return Response(
            { "status": status.HTTP_400_BAD_REQUEST,"error": "Please agree to allow Lokarth to feature this story publicly."},
            status=400
        )

    # ---- Content validation ----
    error = validate_story_content(
        request.data.get("story_title", ""),
        request.data.get("full_description", "")
    )
    if error:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": error}, status=400)

    # ---- Author name validation ----
    author_name = request.data.get("story_author_name")
    if not re.match(r"^[A-Za-z ]{1,30}$", author_name):
        return Response(
            { "status": status.HTTP_400_BAD_REQUEST,"error": "Please enter a valid author name."},
            status=400
        )

    # ---- Image validation ----
    image = request.FILES.get("uploaded_image")
    if not image:
        return Response(
            { "status": status.HTTP_400_BAD_REQUEST,"error": "Please upload a valid image (JPG/PNG, max 5 MB)."},
            status=400
        )

    if image.size > MAX_IMAGE_SIZE:
        return Response(
            { "status": status.HTTP_400_BAD_REQUEST,"error": "Please upload a valid image (JPG/PNG, max 5 MB)."},
            status=400
        )

    try:
        img = Image.open(image)
        width, height = img.size
        if width < 600 or height < 400:
            return Response(
                { "status": status.HTTP_400_BAD_REQUEST,"error": "Uploaded image quality is too low."},
                status=400
            )
    except Exception:
        return Response(
            { "status": status.HTTP_400_BAD_REQUEST,"error": "Please upload a valid image (JPG/PNG, max 5 MB)."},
            status=400
        )
    
    # ---- Charity branding validation ----
    if not user.charity_name or not user.charity_logo:
        return Response(
            { "status": status.HTTP_400_BAD_REQUEST,"error": "Charity name and logo are required to post a story."},
            status=400
        )

    # ---- Create story ----
    story = CharityStory.objects.create(
        story_title=request.data["story_title"],
        full_description=request.data["full_description"],
        story_type=request.data["story_type"],
        donation_type=request.data["donation_type"],
        uploaded_image=image,
        author=user,
        story_author_name=author_name,
        submitted_by="Charity",
        status="PENDING",
        is_published=False,
        is_featured=False
    )

    send_notification_sms(
            user.mobile,
            "Your story has been submitted and is under review for approval."
        )
    # ---- Success response ----
    return Response(
        {
            "status": status.HTTP_200_OK,
            "message": "Your story has been submitted and is under review.",
            "story_id": story.story_id,
            "status": story.status
        },
        status=200
    )



@api_view(["GET"])
def charity_story_list(request):
    tab = request.GET.get("tab")  # all / community / my

    user = get_user_from_token(request)
    if not user:
        return Response({"status": status.HTTP_401_UNAUTHORIZED, "error": "Authentication required"}, status=401)

    # Base queryset: only approved & published charity stories
    charity_stories = CharityStory.objects.filter(
        status="APPROVED",
        is_published=True
    ).order_by("-is_featured", "-created_at")

    if tab == "my":
        if user.role != "charity":
            return Response({"status": status.HTTP_403_FORBIDDEN, "error": "Charity account required for this view"}, status=403)
        charity_stories = charity_stories.filter(author=user)

    elif tab == "community":
        charity_stories = charity_stories.filter(is_featured=True)

    donor_stories = DonorStory.objects.filter(
        status="Approved",
        publish_this_story=True,
        is_deleted=False
    ).order_by("-submitted_on")

    data = []
    for s in charity_stories:
        data.append({
            "story_id": s.story_id,
            "story_title": s.story_title,
            "story_type": s.story_type,
            "donation_type": s.donation_type,
            "image": s.uploaded_image.url if s.uploaded_image else None,
            "created_at": s.created_at,
            "source": "charity"
        })

    for s in donor_stories:
        data.append({
            "story_id": s.story_id,
            "story_title": s.story_title,
            "story_type": s.story_type,
            "donation_type": s.donation_type,
            "image": s.uploaded_image.url if getattr(s, 'uploaded_image', None) else None,
            "created_at": s.submitted_on,
            "source": "donor"
        })

    # Sort combined list by created_at/submitted_on descending
    data.sort(key=lambda x: x.get("created_at") or timezone.now(), reverse=True)

    return Response({"status": status.HTTP_200_OK, "data": data})



@api_view(["GET"])
def charity_story_detail(request, story_id):

    user = get_user_from_token(request)
    if not user:
        return Response({"status": status.HTTP_401_UNAUTHORIZED, "error": "Authentication required"}, status=401)

    story = get_object_or_404(
        CharityStory,
        story_id=story_id,
        status="APPROVED",
        is_published=True
    )

    # --------------------------------------------------
    # INCREMENT VIEW COUNT (SAFE)
    # --------------------------------------------------
    CharityStory.objects.filter(id=story.id).update(
        view_count=F("view_count") + 1
    )
    story.refresh_from_db(fields=["view_count"])

    user = get_user_from_token(request)
    rejection_reason = None

    if user and story.author_id == user.id:
        rejection_reason = story.rejection_reason

    # --------------------------------------------------
    # RESPONSE (UI-ALIGNED)
    # --------------------------------------------------
    return Response({
        "status": status.HTTP_200_OK,

        # 🔹 Story Information
        "story_information": {
            "story_id": story.story_id,
            "story_title": story.story_title,
            "story_type": story.story_type,
            "donation_type": story.donation_type,
            "submitted_on": story.created_at,
            "current_status": story.status
        },

        # 🔹 Story Content
        "story_content": {
            "full_description": story.full_description,
            "uploaded_image": (
                request.build_absolute_uri(story.uploaded_image.url)
                if getattr(story, "uploaded_image", None)
                else None
            ),
            "media": (
                request.build_absolute_uri(story.media.url)
                if getattr(story, "media", None)
                else None
            )
        },

        # Optional but useful
        "view_count": story.view_count
    })



@api_view(["POST"])
def charity_toggle_story_like(request, story_id):

    user = get_user_from_token(request)
    if not user:
        return Response({ "status": status.HTTP_401_UNAUTHORIZED,"error": "Login required"}, status=401)

    story = get_object_or_404(
    CharityStory,
    story_id=story_id,
    status="APPROVED",
    is_published=True
    )


    like, created = CharityStoryLike.objects.get_or_create(
        story=story, user=user
    )

    if not created:
        like.delete()
        return Response({"status": status.HTTP_200_OK,"liked": False})

    return Response({"status": status.HTTP_200_OK,"liked": True})


@api_view(["POST"])
@parser_classes([JSONParser, FormParser, MultiPartParser])
def charity_story_report(request, story_id):

    user = get_user_from_token(request)
    if not user:
        return Response({"error": "Login required"}, status=401)

    story = get_object_or_404(
    CharityStory,
    story_id=story_id,
    status="APPROVED",
    is_published=True
    )


    # Accept both keys and validate
    report_reason = request.data.get("report_reason") or request.data.get("reason")
    description = request.data.get("description") or request.data.get("details")

    if not report_reason or not description:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "report_reason and description are required"}, status=400)

    if CharityStoryReport.objects.filter(story=story, user=user).exists():
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "Already reported"}, status=400)

    CharityStoryReport.objects.create(
        story=story,
        user=user,
        report_reason=report_reason,
        description=description
    )

    return Response({"status": status.HTTP_200_OK, "message": "Report submitted"})




@api_view(["GET", "POST"])
def admin_charity_story_index(request):

    user = get_user_from_token(request)
    if not user or not user.is_staff:
        return Response({ "status": status.HTTP_403_FORBIDDEN,"error": "Admin only"}, status=403)

    qs = CharityStory.objects.all().order_by("-created_at")

    # --------------------------------------------------
    # Accept params from either GET querystring or POST body (form/json)
    # --------------------------------------------------
    def _get_param(key):
        return request.GET.get(key) if request.method == "GET" else request.data.get(key)

    def _get_list_param(key):
        if request.method == "GET":
            return request.GET.getlist(key)
        v = request.data.get(key)
        if v is None:
            return []
        if isinstance(v, (list, tuple)):
            return list(v)
        return [v]

    # STATUS (only apply when explicitly provided)
    status_param = _get_param("status")
    if status_param:
        qs = qs.filter(status__iexact=status_param)

    # --------------------------------------------------
    # STORY ID SEARCH
    # --------------------------------------------------
    story_id = _get_param("story_id")
    if story_id:
        qs = qs.filter(story_id__icontains=story_id)

    # --------------------------------------------------
    # STORY TYPE (NGO / Trust)
    # --------------------------------------------------
    story_types = _get_list_param("story_type")
    if story_types:
        q_obj = Q()
        for v in story_types:
            q_obj |= Q(story_type__iexact=v)
        qs = qs.filter(q_obj)

    # --------------------------------------------------
    # DONATION TYPE (Event / Updates / In Progress)
    # --------------------------------------------------
    donation_types = _get_list_param("donation_type")
    if donation_types:
        q_obj = Q()
        for v in donation_types:
            q_obj |= Q(donation_type__iexact=v)
        qs = qs.filter(q_obj)

    # --------------------------------------------------
    # PROFILE TYPE (Donor / Charity / Both)
    # --------------------------------------------------
    profile_types = _get_list_param("profile_type")
    if profile_types:
        q_obj = Q()
        for v in profile_types:
            q_obj |= Q(profile_type__iexact=v)
        qs = qs.filter(q_obj)

    # --------------------------------------------------
    # SUBMITTED BY (optional admin filter)
    # --------------------------------------------------
    submitted_by = _get_param("submitted_by")
    if submitted_by:
        qs = qs.filter(submitted_by__iexact=submitted_by)

    # --------------------------------------------------
    # DURATION FILTERS
    # --------------------------------------------------
    duration = _get_param("duration")
    now = timezone.now()

    if duration == "today":
        qs = qs.filter(created_at__date=now.date())

    elif duration == "yesterday":
        qs = qs.filter(created_at__date=(now - timedelta(days=1)).date())

    elif duration == "this_week":
        qs = qs.filter(created_at__gte=now - timedelta(days=7))

    elif duration == "this_month":
        qs = qs.filter(created_at__gte=now.replace(day=1))

    # --------------------------------------------------
    # CUSTOM DATE RANGE (From / To)
    # --------------------------------------------------
    from_date = _get_param("from")
    to_date = _get_param("to")

    if from_date:
        try:
            f = datetime.fromisoformat(from_date)
            qs = qs.filter(created_at__gte=f)
        except Exception:
            pass

    if to_date:
        try:
            t = datetime.fromisoformat(to_date)
            if len(to_date) == 10:  # YYYY-MM-DD
                t = t.replace(hour=23, minute=59, second=59)
            qs = qs.filter(created_at__lte=t)
        except Exception:
            pass

    # --------------------------------------------------
    # GENERAL SEARCH (Title)
    # --------------------------------------------------
    search = _get_param("search")
    if search:
        qs = qs.filter(story_title__icontains=search)

    # --------------------------------------------------
    # RESPONSE
    # --------------------------------------------------
    data = []
    for s in qs:
        data.append({
            "story_id": s.story_id,
            "story_title": s.story_title,
            "story_type": s.story_type,
            "donation_type": s.donation_type,
            "profile_type": getattr(s, "profile_type", ""),
            "submitted_on": s.created_at,
            "submitted_by": getattr(s, "submitted_by", ""),
            "status": s.status,
            "published": s.is_published
        })

    return Response({"status": status.HTTP_200_OK, "data": data})


@api_view(["POST"])
@parser_classes([MultiPartParser, FormParser])
def admin_charity_edit_story(request, story_id):

    user = get_user_from_token(request)
    if not user or not user.is_staff:
        return Response({
            "status": status.HTTP_403_FORBIDDEN,
            "error": "Admin only"
        }, status=403)

    story = get_object_or_404(CharityStory, story_id=story_id)
    if story.status == "APPROVED":
        return Response({
            "status": status.HTTP_400_BAD_REQUEST,
            "error": "Approved stories cannot be edited"
        }, status=400)


    for field in [
        "story_title", "full_description",
        "story_type", "donation_type"
    ]:
        if field in request.data:
            setattr(story, field, request.data[field])

    if "uploaded_image" in request.FILES:
        story.uploaded_image = request.FILES["uploaded_image"]

    story.save()

    return Response({"status": status.HTTP_200_OK,"message": "Story updated"})


@api_view(["POST"])
def admin_charity_publish_story(request, story_id):

    user = get_user_from_token(request)
    if not user or not user.is_staff:
        return Response({
            "status": status.HTTP_403_FORBIDDEN,
            "error": "Admin only"
        }, status=403)

    story = get_object_or_404(CharityStory, story_id=story_id)

    # Accept multiple possible keys for backward compatibility
    publish_val = (
        request.data.get("publish")
        if request.data.get("publish") is not None
        else request.data.get("publish_this_story")
        if request.data.get("publish_this_story") is not None
        else request.data.get("is_published")
    )

    # Require explicit publish value
    if publish_val is None:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "publish_this_story is required"}, status=400)

    publish = str(publish_val).lower() in ("yes", "true", "1")

    # Only allow publishing if story has been approved
    if publish and story.status != "APPROVED":
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "Only approved stories can be published"}, status=400)

    story.is_published = publish
    story.save(update_fields=["is_published"])

    return Response({
        "status": status.HTTP_200_OK,
        "published": story.is_published,
        "message": "Publish status updated"
    })






@api_view(["POST"])
def admin_charity_approve_story(request, story_id):
    user = get_user_from_token(request)

    if not user or not (
        getattr(user, "is_staff", False)
        or getattr(user, "is_superuser", False)
        or getattr(user, "role", None) == "admin"
    ):
        return Response({
            "status": status.HTTP_403_FORBIDDEN,
            "error": "Admin privileges required"
        }, status=403)

    story = get_object_or_404(CharityStory, story_id=story_id)

    if story.status != "PENDING":
        return Response(
            { "status": status.HTTP_400_BAD_REQUEST,"error": "Only pending stories can be approved"},
            status=400
        )

    story.status = "APPROVED"
    story.is_published = True
    story.is_featured = True
    story.approved_at = timezone.now()
    story.rejection_reason = None
    story.save(update_fields=[
        "status",
        "is_published",
        "approved_at",
        "rejection_reason"
    ])

    send_notification_sms(
            user.mobile,
            "Your charity story has been approved and is now live."
        )
    return Response(
        {
            "status": status.HTTP_200_OK,
            "message": "Charity story approved successfully",
            "story_id": story.story_id,
            "status": story.status
        },
        status=200
    )


@api_view(["POST"])
def admin_charity_reject_story(request, story_id):
    user = get_user_from_token(request)

    story = get_object_or_404(CharityStory, story_id=story_id)

    # Allow admins/staff or the story author to reject (withdraw) their own pending story
    if not user or not (
        getattr(user, "is_staff", False)
        or getattr(user, "is_superuser", False)
        or getattr(user, "role", None) == "admin"
        or (hasattr(story, 'author') and story.author and user.id == story.author.id)
    ):
        return Response({
            "status": status.HTTP_403_FORBIDDEN,
            "error": "Admin privileges required"
        }, status=403)

    if story.status != "PENDING":
        return Response(
            {
                "status": status.HTTP_400_BAD_REQUEST,
                "error": "Only pending stories can be rejected"},
            status=400
        )

    reason = request.data.get("reason") or request.data.get("rejection_reason")
    if not reason:
        return Response({ "status": status.HTTP_400_BAD_REQUEST,"error": "Rejection reason is required"}, status=400)

    story.status = "REJECTED"
    story.is_published = False
    story.rejection_reason = reason
    story.save(update_fields=[
        "status",
        "is_published",
        "rejection_reason"
    ])

    return Response(
        {
            "status": status.HTTP_200_OK,
            "message": "Charity story rejected",
            "story_id": story.story_id,
            "status": story.status,
            "rejection_reason": reason
        },
        status=200
    )


@api_view(["POST"])
def charity_share_story(request, story_id):

    user = get_user_from_token(request)
    if not user:
        return Response(
            {
                "status": status.HTTP_401_UNAUTHORIZED,
                "error": "Authentication required"},
            status=401
        )

    story = get_object_or_404(
        CharityStory,
        story_id=story_id,
        status="APPROVED",
        is_published=True
    )

    share, created = CharityStoryShare.objects.get_or_create(
        story=story,
        user=user
    )

    if not created:
        return Response({
            "status": status.HTTP_200_OK,
            "shared": False,
            "message": "Story already shared",
            "share_url": f"https://yourdomain.com/charity-stories/{story.story_id}"
        })

    return Response({
        "status": status.HTTP_200_OK,
        "shared": True,
        "message": "Story shared successfully",
        "share_url": f"https://yourdomain.com/charity-stories/{story.story_id}"
    })








#Lokarth Stories 
@api_view(["POST"])
def lokarth_admin_create_story(request):
    user = get_user_from_token(request)
    if not require_admin(user):
        return Response({"status": status.HTTP_403_FORBIDDEN, "error": "Admin only"}, status=403)

    story = LokarthStory.objects.create(
        title=request.data["title"],
        description=request.data["description"],
        story_type=request.data["story_type"],
        donation_type=request.data["donation_type"],
        submitted_by="LOKARTH",
        author_name="Lokarth Team",
        author_role="Admin",
        status="APPROVED",
        is_published=True,
        published_at=timezone.now()
    )

    LokarthStoryAuditLog.objects.create(
        story=story,
        admin=user,
        action="CREATED"
    )

    return Response({
        "status": status.HTTP_200_OK,
        "title": "Lokarth Story Created",
        "message": "Lokarth story created successfully",
        "story_id": story.story_id
    })


@api_view(["POST"])
def lokarth_admin_approve_story(request, story_id):
    user = get_user_from_token(request)
    if not require_admin(user):
        return Response({"status": status.HTTP_403_FORBIDDEN, "error": "Admin only"}, status=403)

    try:
        story = get_object_or_404(
            LokarthStory,
            story_id=story_id,
            status="PENDING",
            is_deleted=False
        )
    except Http404:
        return Response({
            "status": status.HTTP_404_NOT_FOUND,
            "error": "Lokarth story not found or not in pending state"
        }, status=status.HTTP_404_NOT_FOUND)

    story.status = "APPROVED"
    story.is_published = True
    story.published_at = timezone.now()
    story.rejection_reason = None
    story.save()

    LokarthStoryAuditLog.objects.create(
        story=story,
        admin=user,
        action="APPROVED"
    )

    return Response({
        "status": status.HTTP_200_OK,
        "title": "Lokarth Story Approved",
        "message": "Lokarth Story approved and published"
    })

@api_view(["POST"])
def lokarth_admin_reject_story(request, story_id):
    user = get_user_from_token(request)
    if not require_admin(user):
        return Response({"status": status.HTTP_403_FORBIDDEN, "error": "Admin only"}, status=403)

    reason = request.data.get("rejection_reason")
    if not reason or len(reason) < 10:
        return Response(
            {
                "status": status.HTTP_400_BAD_REQUEST,
                "error": "Rejection reason must be at least 10 characters"},
            status=400
        )

    story = get_object_or_404(
        LokarthStory,
        story_id=story_id,
        status="PENDING",
        is_deleted=False
    )

    story.status = "REJECTED"
    story.is_published = False
    story.rejection_reason = reason
    story.save()

    LokarthStoryAuditLog.objects.create(
        story=story,
        admin=user,
        action="REJECTED",
        remarks=reason
    )

    return Response({
        "status": status.HTTP_200_OK,
        "title": "Lokarth Story Rejected",
        "message": "Lokarth Story rejected successfully",
        "rejection_reason": reason
    })



@api_view(["POST"])
def lokarth_admin_edit_story(request, story_id):
    user = get_user_from_token(request)
    if not require_admin(user):
        return Response({"status": status.HTTP_403_FORBIDDEN, "error": "Admin only"}, status=403)

    story = get_object_or_404(
        LokarthStory,
        story_id=story_id,
        is_deleted=False
    )

    story.title = request.data.get("title", story.title)
    story.description = request.data.get("description", story.description)
    story.story_type = request.data.get("story_type", story.story_type)
    story.donation_type = request.data.get("donation_type", story.donation_type)
    story.admin_notes = request.data.get("admin_notes", story.admin_notes)
    story.save()

    LokarthStoryAuditLog.objects.create(
        story=story,
        admin=user,
        action="EDITED"
    )

    return Response({
        "status": status.HTTP_200_OK,
        "title": "Lokarth Story Updated",
        "message": "Lokarth Story updated successfully"
    })


@api_view(["DELETE"])
def lokarth_admin_delete_story(request, story_id):
    user = get_user_from_token(request)
    if not require_admin(user):
        return Response({"status": status.HTTP_403_FORBIDDEN, "error": "Admin only"}, status=403)

    story = get_object_or_404(
        LokarthStory,
        story_id=story_id,
        is_deleted=False
    )

    story.is_deleted = True
    story.is_published = False
    story.save()

    LokarthStoryAuditLog.objects.create(
        story=story,
        admin=user,
        action="DELETED"
    )

    return Response({
        "status": status.HTTP_200_OK,
        "title": "Lokarth Story Deleted",
        "message": "Lokarth Story deleted successfully"
    })


@api_view(["POST"])
def lokarth_admin_toggle_like_story(request, story_id):
    user = get_user_from_token(request)
    if not require_admin(user):
        return Response({"status": status.HTTP_403_FORBIDDEN, "error": "Admin only"}, status=403)

    story = get_object_or_404(
        LokarthStory,
        story_id=story_id,
        status="APPROVED",
        is_deleted=False
    )

    story.is_featured = not story.is_featured
    story.save()

    LokarthStoryAuditLog.objects.create(
        story=story,
        admin=user,
        action="FEATURED" if story.is_featured else "UNFEATURED"
    )

    return Response({
        "status": status.HTTP_200_OK,
        "title": "Lokarth Story liked",
        "message": "Lokarth story liked successfully",
        "is_featured": story.is_featured
    })


@api_view(["GET"])
def lokarth_admin_story_index(request):
    user = get_user_from_token(request)
    if not require_admin(user):
        return Response({"status": status.HTTP_403_FORBIDDEN, "error": "Admin only"}, status=403)

    qs = LokarthStory.objects.filter(is_deleted=False).order_by("-submitted_at")

    # Filters
    status_param = request.GET.get("status")
    if status_param:
        qs = qs.filter(status=status_param)

    submitted_by = request.GET.get("submitted_by")
    if submitted_by:
        qs = qs.filter(submitted_by=submitted_by)

    donation_type = request.GET.get("donation_type")
    if donation_type:
        qs = qs.filter(donation_type=donation_type)

    from_date = request.GET.get("from_date")
    to_date = request.GET.get("to_date")
    if from_date:
        qs = qs.filter(submitted_at__date__gte=from_date)
    if to_date:
        qs = qs.filter(submitted_at__date__lte=to_date)

    search = request.GET.get("search")
    if search:
        qs = qs.filter(
            Q(title__icontains=search) |
            Q(story_id__icontains=search)
        )

    data = qs.values(
        "story_id",
        "title",
        "submitted_by",
        "story_type",
        "status",
        "submitted_at"
    )

    return Response({
        "status": status.HTTP_200_OK,
        "title": "Lokarth Story Index",
        "message": "Lokarth Story index retrieved successfully",
        "data": data
    })


@api_view(["GET"])
def lokarth_admin_story_detail(request, story_id):
    user = get_user_from_token(request)
    if not require_admin(user):
        return Response({"status": status.HTTP_403_FORBIDDEN, "error": "Admin only"}, status=403)

    story = get_object_or_404(
        LokarthStory,
        story_id=story_id,
        is_deleted=False
    )

    return Response({
        "status": status.HTTP_200_OK,
        "title": "Lokarth Story Detail",
        "message": "Lokarth Story detail retrieved successfully",
        "story": {
            "story_id": story.story_id,
            "title": story.title,
            "description": story.description,
            "story_type": story.story_type,
            "donation_type": story.donation_type,
            "submitted_by": story.submitted_by,
            "author_name": story.author_name,
            "author_role": story.author_role,
            "status": story.status,
            "rejection_reason": story.rejection_reason,
            "is_published": story.is_published,
            "visibility": story.visibility,
            "is_featured": story.is_featured,
            "image": story.image.url if story.image else None,
            "media": story.media.url if story.media else None,
            "submitted_at": story.submitted_at,
            "published_at": story.published_at
        }
    })

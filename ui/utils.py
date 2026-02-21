import random
from datetime import datetime, timedelta
from django.conf import settings
from rest_framework_simplejwt.authentication import JWTAuthentication
import requests
import jwt
from .models import User, PasswordResetOTP
from twilio.rest import Client
import re
from django.utils import timezone
from django.contrib.auth.hashers import make_password, check_password
# from .email import send_password_change_email
from django.db.models import Max
from .models import CharityProfile

from django.utils.html import strip_tags

BAD_WORDS = ["badword1", "badword2"]

def profanity_check(text):
    for word in BAD_WORDS:
        if word.lower() in text.lower():
            return False
    return True

def html_injection_check(text):
    clean = strip_tags(text)
    return clean == text

def validate_story_content(title, description):
    if len(title) < 5 or len(title) > 100:
        return "Please enter a story title between 5 and 100 characters."

    if len(description) < 50 or len(description) > 2000:
        return "Description must be between 50 and 2000 characters."

    if not profanity_check(title + description):
        return "Inappropriate language detected in content."

    if not html_injection_check(title + description):
        return "Invalid content detected."

    return None


BAD_WORDS1= ["abuse1", "abuse2"]  # replace later
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB


def validate_Charitystory_content(title, description):
    if not (5 <= len(title) <= 100):
        return "Please enter a story title between 5 and 100 characters."

    if not (50 <= len(description) <= 2000):
        return "Description must be between 50 and 2000 characters."

    # HTML / Script injection
    if title != strip_tags(title) or description != strip_tags(description):
        return "Invalid content detected."

    # Profanity check
    content = f"{title} {description}".lower()
    for word in BAD_WORDS1:
        if word in content:
            return "Inappropriate language detected in content."

    return None



def generate_charity_id():
    last = CharityProfile.objects.aggregate(
        max_id=Max("charity_id")
    )["max_id"]

    if not last:
        return "CHL-001"

    num = int(last.split("-")[1]) + 1
    return f"CHL-{str(num).zfill(3)}" 



# ---------------- OTP ----------------
def generate_otp():
    """Generate a 6-digit OTP as string"""
    return str(random.randint(100000, 999999))


def send_otp_sms(mobile, otp):
    """Send OTP via Twilio"""
    if not mobile.startswith("+"):
        mobile = f"+91{mobile}"  # Add country code

    # Debug print
    if settings.DEBUG:
        print(f"[DEBUG] OTP for {mobile}: {otp}")

    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
    data = {
        "From": settings.TWILIO_PHONE_NUMBER,
        "To": mobile,
        "Body": f"Your OTP is {otp}"
    }

    try:
        response = requests.post(
            url,
            data=data,
            auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        )
        if response.status_code in [200, 201]:
            print(f"OTP sent to {mobile}")
            return True
        else:
            print(f"Failed to send OTP: {response.text}")
            return False
    except Exception as e:
        print(f"Exception sending OTP: {e}")
        return False


# ---------------- JWT ----------------
def generate_jwt(user):
    payload = {
        "user_id": user.id,       
        "mobile": user.mobile,
        "role": user.role,
        "iat": datetime.utcnow(),  
        "exp": datetime.utcnow() + timedelta(hours=1),
    }

    token = jwt.encode(
        payload,
        settings.SECRET_KEY,
        algorithm="HS256"
    )

    return token

    

def get_user_from_token(request):
    auth_header = request.headers.get("Authorization")

    if not auth_header:
        print(" No Authorization header")
        return None

    try:
        token_type, token = auth_header.split(" ")
        if token_type.lower() != "bearer":
            print(" Token is not Bearer")
            return None

        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        print("JWT payload:", payload)

        user_id = payload.get("user_id")
        if not user_id:
            print(" user_id missing in token")
            return None

        return User.objects.get(id=user_id)

    except Exception as e:
        print(" Token error:", str(e))
        return None



def send_notification_sms(mobile, message):
    if not mobile.startswith("+"):
        mobile = f"+91{mobile}"

    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"

    data = {
        "From": settings.TWILIO_PHONE_NUMBER,
        "To": mobile,
        "Body": message
    }

    try:
        response = requests.post(
            url,
            data=data,
            auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        )

        if response.status_code in [200, 201]:
            print(f" Notification SMS sent to {mobile}")
            return True
        else:
            print(" Notification SMS failed:", response.text)
            return False

    except Exception as e:
        print(" Exception sending notification SMS:", e)
        return False
    
def send_whatsapp_message(mobile, message):
    try:
        client = Client(
            settings.TWILIO_ACCOUNT_SID,
            settings.TWILIO_AUTH_TOKEN
        )

        to_number = f"whatsapp:+91{mobile}"
        from_number = f"whatsapp:{settings.TWILIO_WHATSAPP_NUMBER}"

        msg = client.messages.create(
            body=message,
            from_=from_number,
            to=to_number
        )

        print("✅ WhatsApp sent, SID:", msg.sid)
        return True

    except Exception as e:
        print("❌ WhatsApp failed:", str(e))
        return False



#forgetpassword
def validate_password_rules(password):
    if len(password) < 8 or len(password) > 12:
        return "Password must be 8–12 characters"

    if not re.search(r"[A-Z]", password):
        return "Must contain uppercase letter"

    if not re.search(r"[a-z]", password):
        return "Must contain lowercase letter"

    if not re.search(r"\d", password):
        return "Must contain number"

    if not re.search(r"[!@#$%^&*]", password):
        return "Must contain special character"

    return None

def create_password_reset_otp(user):
    otp = random.randint(1000, 9999)

    PasswordResetOTP.objects.filter(user=user).delete()

    record = PasswordResetOTP.objects.create(
        user=user,
        otp_hash=make_password(str(otp)),
        expires_at=timezone.now() + timedelta(minutes=5)
    )

    return otp, record


def notify_password_changed(user):
    now = timezone.now().strftime("%d %b %Y, %I:%M %p")

    message = (
        f"Password Updated Successfully\n"
        f"Your Lokarth account password was changed on {now}.\n"
        f"If this wasn’t you, contact support immediately.\n"
        f"— Team Lokarth"
    )

    # ✅ Send SMS
    send_notification_sms(user.mobile, message)

    # ✅ Send WhatsApp using SAME mobile number
    send_whatsapp_message(user.mobile, message)

from django.http import Http404


def get_object_or_404(model, **filters):
    """Return object if found, else raise Http404 (compatible with Django shortcut).

    Many view functions call `get_object_or_404(...)` and expect an exception
    when the object is missing. Previously this returned `None`, causing
    AttributeError later when code tried to access attributes on the result.
    """
    try:
        return model.objects.get(**filters)
    except model.DoesNotExist:
        raise Http404(f"{model.__name__} matching query does not exist.")
   

def validate_blog_action(blog):
    now = timezone.now()

    if blog.publish_status == "ARCHIVED":
        return "Archived blogs cannot be liked, shared, or reported"

    if blog.publish_status != "PUBLISHED":
        return "Blog is not published"

    if blog.publish_date and blog.publish_date > now:
        return "Blog is scheduled and not yet live"

    return None




#Lokarth story content validation
def require_admin(user):
    return user and user.is_staff

from django.test import TestCase, Client
from ui.models import User, OTP, DonorProfile, CharityProfile
import json

class EndpointFlowTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.donor_mobile = "9876543210"
        self.charity_mobile = "9876543211"
        self.otp = "123456"
        self.content_type = "application/json"

    def test_donor_flow(self):
        print("\nTesting Donor Flow...")
        
        # 1. Signup
        res = self.client.post("/api/signup/", 
            data=json.dumps({"mobile": self.donor_mobile}), 
            content_type=self.content_type)
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()['user_exists'])

        # 2. Verify OTP
        res = self.client.post("/api/verify-otp/", 
            data=json.dumps({"mobile": self.donor_mobile, "otp": self.otp}), 
            content_type=self.content_type)
        self.assertEqual(res.status_code, 200)
        user_id = res.json()['user_id']
        self.assertTrue(User.objects.filter(id=user_id, is_verified=True).exists())

        # 3. Select Role
        res = self.client.post("/api/select-role/", 
            data=json.dumps({"user_id": user_id, "role": "donor"}), 
            content_type=self.content_type)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['role'], 'donor')

        # 4. Donor Onboarding
        res = self.client.post("/api/onboarding/donor/", 
            data=json.dumps({
                "user_id": user_id,
                "first_name": "TestDonor",
                "email": "test@example.com",
                "categories": "Food,Education",
                "pincode": "123456"
            }), 
            content_type=self.content_type)
        self.assertEqual(res.status_code, 201)
        self.assertTrue(DonorProfile.objects.filter(user_id=user_id).exists())

        # 5. Signin
        res = self.client.post("/api/signin/", 
            data=json.dumps({"mobile": self.donor_mobile}), 
            content_type=self.content_type)
        self.assertEqual(res.status_code, 200)

        # 6. Verify Signin OTP
        res = self.client.post("/api/signin/verify/", 
            data=json.dumps({"mobile": self.donor_mobile, "otp": self.otp}), 
            content_type=self.content_type)
        self.assertEqual(res.status_code, 200)

        # 7. Set Password
        res = self.client.post("/api/set-password/", 
            data=json.dumps({
                "user_id": user_id,
                "password": "Password123",
                "confirm_password": "Password123"
            }), 
            content_type=self.content_type)
        self.assertEqual(res.status_code, 200)

        # 8. Login with Password
        res = self.client.post("/api/login-password/", 
            data=json.dumps({
                "mobile": self.donor_mobile,
                "password": "Password123"
            }), 
            content_type=self.content_type)
        self.assertEqual(res.status_code, 200)

    def test_charity_flow(self):
        print("\nTesting Charity Flow...")
        
        # 1. Signup
        res = self.client.post("/api/signup/", 
            data=json.dumps({"mobile": self.charity_mobile}), 
            content_type=self.content_type)
        self.assertEqual(res.status_code, 200)

        # 2. Verify OTP
        res = self.client.post("/api/verify-otp/", 
            data=json.dumps({"mobile": self.charity_mobile, "otp": self.otp}), 
            content_type=self.content_type)
        self.assertEqual(res.status_code, 200)
        user_id = res.json()['user_id']

        # 3. Select Role
        res = self.client.post("/api/select-role/", 
            data=json.dumps({"user_id": user_id, "role": "charity"}), 
            content_type=self.content_type)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['role'], 'charity')

        # 4. Charity Onboarding
        res = self.client.post("/api/onboarding/charity/", 
            data=json.dumps({
                "user_id": user_id,
                "contact_name": "Test Charity",
                "email": "charity@example.com",
                "designation": "Director",
                "organization_name": "Test Org",
                "category": "NGO",
                "pincode": "123456"
            }), 
            content_type=self.content_type)
        self.assertEqual(res.status_code, 201)
        self.assertTrue(CharityProfile.objects.filter(user_id=user_id).exists())

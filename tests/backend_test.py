"""Backend tests for The Neoverse memory/performance optimization.

Tests that list endpoints return slim payloads (excluding heavy base64 fields)
while detail endpoints return full documents, and that admin CRUD operations
auto-generate thumbnails.
"""
import requests
import sys
import json
from typing import Dict, Any, Optional

# Public backend URL
BASE_URL = "https://the-archive-3.preview.emergentagent.com/api"
ADMIN_PASSWORD = "FzHdGK7xiBUJ81gr8HmxaVJja0ci"


class NeoverseAPITester:
    def __init__(self):
        self.token: Optional[str] = None
        self.tests_run = 0
        self.tests_passed = 0
        self.tests_failed = 0
        self.failures: list = []

    def log_pass(self, test_name: str, details: str = ""):
        self.tests_passed += 1
        print(f"✅ PASS: {test_name}")
        if details:
            print(f"   {details}")

    def log_fail(self, test_name: str, reason: str):
        self.tests_failed += 1
        self.failures.append({"test": test_name, "reason": reason})
        print(f"❌ FAIL: {test_name}")
        print(f"   Reason: {reason}")

    def test_admin_login(self) -> bool:
        """Test admin authentication."""
        self.tests_run += 1
        print("\n🔍 Testing admin login...")
        
        try:
            response = requests.post(
                f"{BASE_URL}/admin/login",
                json={"password": ADMIN_PASSWORD},
                timeout=10
            )
            
            if response.status_code != 200:
                self.log_fail("Admin login", f"Expected 200, got {response.status_code}")
                return False
            
            data = response.json()
            if "access_token" not in data:
                self.log_fail("Admin login", "No access_token in response")
                return False
            
            self.token = data["access_token"]
            self.log_pass("Admin login", f"Token received, expires_in: {data.get('expires_in')}s")
            return True
            
        except Exception as e:
            self.log_fail("Admin login", str(e))
            return False

    def test_list_endpoint_slim(
        self,
        endpoint: str,
        excluded_fields: list,
        required_fields: list = None,
        expected_size_kb: int = None
    ) -> Dict[str, Any]:
        """Test that a list endpoint excludes heavy fields and includes required fields."""
        self.tests_run += 1
        test_name = f"List endpoint {endpoint} (slim payload)"
        print(f"\n🔍 Testing {test_name}...")
        
        try:
            response = requests.get(f"{BASE_URL}{endpoint}", timeout=10)
            
            if response.status_code != 200:
                self.log_fail(test_name, f"Expected 200, got {response.status_code}")
                return {}
            
            data = response.json()
            if not isinstance(data, list):
                self.log_fail(test_name, f"Expected list, got {type(data)}")
                return {}
            
            # Measure payload size
            payload_size = len(response.content)
            payload_kb = payload_size / 1024
            
            # Check if any excluded fields are present
            violations = []
            if data:  # Only check if there are items
                for item in data:
                    for field in excluded_fields:
                        if field in item and item[field] is not None:
                            violations.append(f"Item {item.get('slug', item.get('id', 'unknown'))} contains excluded field '{field}'")
            
            # Check if required fields are present
            missing_required = []
            if required_fields and data:
                for item in data:
                    for field in required_fields:
                        if field not in item:
                            missing_required.append(f"Item {item.get('slug', item.get('id', 'unknown'))} missing required field '{field}'")
            
            if violations:
                self.log_fail(test_name, f"Excluded fields found: {violations[:3]}")  # Show first 3
                return {"size_kb": payload_kb, "count": len(data)}
            
            if missing_required:
                self.log_fail(test_name, f"Missing required fields: {missing_required[:3]}")
                return {"size_kb": payload_kb, "count": len(data)}
            
            details = f"Size: {payload_kb:.1f}KB, Items: {len(data)}"
            if expected_size_kb:
                if payload_kb > expected_size_kb * 1.5:  # Allow 50% margin
                    self.log_fail(test_name, f"Payload too large: {payload_kb:.1f}KB (expected ~{expected_size_kb}KB)")
                    return {"size_kb": payload_kb, "count": len(data)}
                details += f" (expected ~{expected_size_kb}KB)"
            
            self.log_pass(test_name, details)
            return {"size_kb": payload_kb, "count": len(data), "data": data}
            
        except Exception as e:
            self.log_fail(test_name, str(e))
            return {}

    def test_detail_endpoint_full(
        self,
        endpoint: str,
        slug: str,
        required_fields: list,
        expected_size_kb: int = None
    ) -> Dict[str, Any]:
        """Test that a detail endpoint returns full document with all fields."""
        self.tests_run += 1
        test_name = f"Detail endpoint {endpoint}/{slug} (full payload)"
        print(f"\n🔍 Testing {test_name}...")
        
        try:
            response = requests.get(f"{BASE_URL}{endpoint}/{slug}", timeout=10)
            
            if response.status_code != 200:
                self.log_fail(test_name, f"Expected 200, got {response.status_code}")
                return {}
            
            data = response.json()
            payload_size = len(response.content)
            payload_kb = payload_size / 1024
            
            # Check if all required fields are present
            missing = [field for field in required_fields if field not in data or data[field] is None]
            
            if missing:
                self.log_fail(test_name, f"Missing required fields: {missing}")
                return {"size_kb": payload_kb}
            
            details = f"Size: {payload_kb:.1f}KB"
            if expected_size_kb:
                details += f" (expected ~{expected_size_kb}KB)"
            
            self.log_pass(test_name, details)
            return {"size_kb": payload_kb, "data": data}
            
        except Exception as e:
            self.log_fail(test_name, str(e))
            return {}

    def test_admin_update_generates_thumbnail(
        self,
        collection: str,
        item_id: str,
        image_field: str,
        thumbnail_field: str,
        test_image_data_uri: str
    ) -> bool:
        """Test that admin update auto-generates thumbnail."""
        self.tests_run += 1
        test_name = f"Admin update {collection}/{item_id} generates {thumbnail_field}"
        print(f"\n🔍 Testing {test_name}...")
        
        if not self.token:
            self.log_fail(test_name, "No admin token available")
            return False
        
        try:
            # First, get the current item to build the update payload
            response = requests.get(
                f"{BASE_URL}/{collection}",
                timeout=10
            )
            
            if response.status_code != 200:
                self.log_fail(test_name, f"Failed to fetch {collection} list: {response.status_code}")
                return False
            
            items = response.json()
            target_item = None
            for item in items:
                if item.get("id") == item_id:
                    target_item = item
                    break
            
            if not target_item:
                self.log_fail(test_name, f"Item {item_id} not found in {collection}")
                return False
            
            # Get full item details
            slug = target_item.get("slug")
            detail_response = requests.get(
                f"{BASE_URL}/{collection}/{slug}",
                timeout=10
            )
            
            if detail_response.status_code != 200:
                self.log_fail(test_name, f"Failed to fetch detail: {detail_response.status_code}")
                return False
            
            full_item = detail_response.json()
            
            # Update with test image
            update_payload = {**full_item}
            update_payload[image_field] = test_image_data_uri
            
            # Remove fields that shouldn't be in the update payload
            for field in ["id", "created_at", "updated_at"]:
                update_payload.pop(field, None)
            
            update_response = requests.put(
                f"{BASE_URL}/admin/{collection}/{item_id}",
                json=update_payload,
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=10
            )
            
            if update_response.status_code != 200:
                self.log_fail(test_name, f"Update failed: {update_response.status_code} - {update_response.text}")
                return False
            
            updated_item = update_response.json()
            
            # Check if thumbnail was generated
            if thumbnail_field not in updated_item or not updated_item[thumbnail_field]:
                self.log_fail(test_name, f"Thumbnail field '{thumbnail_field}' not generated")
                return False
            
            thumbnail = updated_item[thumbnail_field]
            if not thumbnail.startswith("data:image/"):
                self.log_fail(test_name, f"Thumbnail is not a data URI: {thumbnail[:50]}")
                return False
            
            thumbnail_size = len(thumbnail)
            thumbnail_kb = thumbnail_size / 1024
            
            self.log_pass(test_name, f"Thumbnail generated: {thumbnail_kb:.1f}KB")
            return True
            
        except Exception as e:
            self.log_fail(test_name, str(e))
            return False

    def test_list_with_status_all(self, endpoint: str, excluded_fields: list) -> bool:
        """Test that list endpoint with ?status=all also honors projections."""
        self.tests_run += 1
        test_name = f"List endpoint {endpoint}?status=all (projections honored)"
        print(f"\n🔍 Testing {test_name}...")
        
        try:
            response = requests.get(f"{BASE_URL}{endpoint}?status=all", timeout=10)
            
            if response.status_code != 200:
                self.log_fail(test_name, f"Expected 200, got {response.status_code}")
                return False
            
            data = response.json()
            if not isinstance(data, list):
                self.log_fail(test_name, f"Expected list, got {type(data)}")
                return False
            
            # Check if any excluded fields are present
            violations = []
            if data:
                for item in data:
                    for field in excluded_fields:
                        if field in item and item[field] is not None:
                            violations.append(f"Item {item.get('slug', 'unknown')} contains excluded field '{field}'")
            
            if violations:
                self.log_fail(test_name, f"Excluded fields found: {violations[:3]}")
                return False
            
            self.log_pass(test_name, f"Items: {len(data)}, projections honored")
            return True
            
        except Exception as e:
            self.log_fail(test_name, str(e))
            return False

    def print_summary(self):
        """Print test summary."""
        print("\n" + "="*60)
        print("TEST SUMMARY")
        print("="*60)
        print(f"Total tests run: {self.tests_run}")
        print(f"Passed: {self.tests_passed} ✅")
        print(f"Failed: {self.tests_failed} ❌")
        print(f"Success rate: {(self.tests_passed/self.tests_run*100):.1f}%")
        
        if self.failures:
            print("\n" + "="*60)
            print("FAILURES")
            print("="*60)
            for failure in self.failures:
                print(f"\n❌ {failure['test']}")
                print(f"   {failure['reason']}")
        
        print("\n" + "="*60)
        return self.tests_failed == 0


def main():
    print("="*60)
    print("NEOVERSE BACKEND TESTS - Memory/Performance Optimization")
    print("="*60)
    
    tester = NeoverseAPITester()
    
    # Test 1: Admin login
    if not tester.test_admin_login():
        print("\n❌ Admin login failed, cannot proceed with admin tests")
        tester.print_summary()
        return 1
    
    # Test 2: Albums list endpoint (slim)
    albums_result = tester.test_list_endpoint_slim(
        endpoint="/albums",
        excluded_fields=[
            "cover_image_url", "hero_image_url", "booklet_pages",
            "lore", "visual_symbolism", "embed_html", "recovered_fragments", "songs"
        ],
        required_fields=["cover_thumbnail"],  # Thumbnails should be present
        expected_size_kb=265
    )
    
    # Test 3: Albums detail endpoint (full) - use burn-bright-stay-free if available
    if albums_result.get("data"):
        # Find burn-bright-stay-free or use first album
        test_album_slug = None
        for album in albums_result["data"]:
            if album.get("slug") == "burn-bright-stay-free":
                test_album_slug = "burn-bright-stay-free"
                break
        
        if not test_album_slug and albums_result["data"]:
            test_album_slug = albums_result["data"][0].get("slug")
        
        if test_album_slug:
            tester.test_detail_endpoint_full(
                endpoint="/albums",
                slug=test_album_slug,
                required_fields=["cover_image_url", "songs"],
                expected_size_kb=3200 if test_album_slug == "burn-bright-stay-free" else None
            )
    
    # Test 4: Symbols list endpoint (slim)
    symbols_result = tester.test_list_endpoint_slim(
        endpoint="/symbols",
        excluded_fields=["image_url", "glyph_svg", "full_description"],
        required_fields=["image_thumbnail"],
        expected_size_kb=3
    )
    
    # Test 5: Symbols detail endpoint (full)
    if symbols_result.get("data") and symbols_result["data"]:
        test_symbol_slug = symbols_result["data"][0].get("slug")
        if test_symbol_slug:
            tester.test_detail_endpoint_full(
                endpoint="/symbols",
                slug=test_symbol_slug,
                required_fields=["image_url"]
            )
    
    # Test 6: Observatory list endpoint (slim)
    observatory_result = tester.test_list_endpoint_slim(
        endpoint="/observatory",
        excluded_fields=["image_url", "description", "symbolism"],
        required_fields=["image_thumbnail"],
        expected_size_kb=15
    )
    
    # Test 7: Observatory detail endpoint (full) - test Saint Neo if available
    if observatory_result.get("data"):
        test_art_slug = None
        for art in observatory_result["data"]:
            if "saint" in art.get("slug", "").lower() or "neo" in art.get("slug", "").lower():
                test_art_slug = art.get("slug")
                break
        
        if not test_art_slug and observatory_result["data"]:
            test_art_slug = observatory_result["data"][0].get("slug")
        
        if test_art_slug:
            tester.test_detail_endpoint_full(
                endpoint="/observatory",
                slug=test_art_slug,
                required_fields=["image_url"]
            )
    
    # Test 8: Roadhouse list endpoint (slim)
    roadhouse_result = tester.test_list_endpoint_slim(
        endpoint="/roadhouse",
        excluded_fields=["image_url", "body"],
        expected_size_kb=3
    )
    
    # Test 9: Roadhouse detail endpoint (full)
    if roadhouse_result.get("data") and roadhouse_result["data"]:
        test_post_slug = roadhouse_result["data"][0].get("slug")
        if test_post_slug:
            tester.test_detail_endpoint_full(
                endpoint="/roadhouse",
                slug=test_post_slug,
                required_fields=["body"]
            )
    
    # Test 10: Library list endpoint (slim)
    library_result = tester.test_list_endpoint_slim(
        endpoint="/library",
        excluded_fields=["body", "marginal_notes"],
        expected_size_kb=1
    )
    
    # Test 11: Library detail endpoint (full)
    if library_result.get("data") and library_result["data"]:
        test_entry_slug = library_result["data"][0].get("slug")
        if test_entry_slug:
            tester.test_detail_endpoint_full(
                endpoint="/library",
                slug=test_entry_slug,
                required_fields=["body"]
            )
    
    # Test 12: Albums list with ?status=all honors projections
    tester.test_list_with_status_all(
        endpoint="/albums",
        excluded_fields=[
            "cover_image_url", "hero_image_url", "booklet_pages",
            "lore", "visual_symbolism", "embed_html", "recovered_fragments", "songs"
        ]
    )
    
    # Test 13: Admin update generates thumbnail (if we have an album to test with)
    # Using a small test image data URI
    test_image = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    
    if albums_result.get("data") and albums_result["data"]:
        test_album_id = albums_result["data"][0].get("id")
        if test_album_id:
            tester.test_admin_update_generates_thumbnail(
                collection="albums",
                item_id=test_album_id,
                image_field="cover_image_url",
                thumbnail_field="cover_thumbnail",
                test_image_data_uri=test_image
            )
    
    # Print summary
    success = tester.print_summary()
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())

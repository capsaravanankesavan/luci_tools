#!/usr/bin/env python3
"""
Script to get coupons for users from CSV using v2/coupon API.
Reads UIDs from payload/users.csv and fetches coupons for each user.
"""

import csv
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

try:
    import requests
except ImportError:
    print("Error: 'requests' library is required. Install it with: pip install requests", file=sys.stderr)
    sys.exit(1)

# Configuration
BASE_DIR = Path(__file__).parent
PAYLOAD_DIR = BASE_DIR / "payload"
LOG_DIR = BASE_DIR / "log"

# API Endpoints
GET_COUPONS_URL = "https://nightly.intouch.capillarytech.com/v2/coupon"


def setup_logging():
    """Set up logging to file only (detailed logs)."""
    # Create log directory if it doesn't exist
    LOG_DIR.mkdir(exist_ok=True)
    
    # Create log filename with date
    log_date = datetime.now().strftime("%Y-%m-%d")
    log_file = LOG_DIR / f"log_v2getcoupons_{log_date}.txt"
    
    # Configure logging to file only
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
        handlers=[
            logging.FileHandler(log_file, mode='a', encoding='utf-8')
        ]
    )
    
    logger = logging.getLogger(__name__)
    logger.info(f"Logging initialized. Log file: {log_file}")
    return logger, log_file


def log_request(logger, method, url, headers=None, params=None):
    """Log HTTP request details."""
    logger.info("=" * 80)
    logger.info(f"REQUEST: {method} {url}")
    logger.info("-" * 80)
    
    if params:
        logger.info(f"Query Parameters: {json.dumps(params, indent=2)}")
    
    if headers:
        # Mask sensitive headers for security
        safe_headers = {}
        for key, value in headers.items():
            if key.lower() in ['authorization', 'x-api-key', 'api-key', 'cookie']:
                safe_headers[key] = "***MASKED***"
            else:
                safe_headers[key] = value
        logger.info(f"Headers: {json.dumps(safe_headers, indent=2)}")
    
    logger.info("-" * 80)


def log_response(logger, response, include_body=True):
    """Log HTTP response details."""
    logger.info("-" * 80)
    logger.info(f"RESPONSE: Status {response.status_code} {response.reason}")
    logger.info(f"Response Headers: {dict(response.headers)}")
    
    if include_body:
        try:
            # Try to parse as JSON for pretty printing
            response_json = response.json()
            logger.info(f"Response Body: {json.dumps(response_json, indent=2)}")
        except (json.JSONDecodeError, ValueError):
            # If not JSON, log as text (truncate if too long)
            response_text = response.text
            if len(response_text) > 1000:
                logger.info(f"Response Body (truncated): {response_text[:1000]}...")
            else:
                logger.info(f"Response Body: {response_text}")
    
    logger.info("=" * 80)


def load_text_file(file_path):
    """Load text file and return content as string."""
    with open(file_path, 'r') as f:
        return f.read().strip()


def load_json_with_replacements(file_path, replacements):
    """Load JSON file as text, replace placeholders, then parse.
    This handles placeholders in both string and numeric values."""
    with open(file_path, 'r') as f:
        content = f.read()
    
    # Replace all placeholders
    for placeholder, value in replacements.items():
        content = content.replace(placeholder, str(value))
    
    return json.loads(content)


def load_headers():
    """Load request headers from req_headers.json and replace auth placeholder."""
    headers_file = PAYLOAD_DIR / "req_headers.json"
    if not headers_file.exists():
        raise FileNotFoundError(f"Headers file not found: {headers_file}")
    
    auth_file = PAYLOAD_DIR / "basic_auth.txt"
    if not auth_file.exists():
        raise FileNotFoundError(f"Auth file not found: {auth_file}")
    
    basic_auth = load_text_file(auth_file)
    headers = load_json_with_replacements(headers_file, {"{{basicAuth}}": basic_auth})
    return headers


def read_users_from_csv():
    """Read users from CSV file and return list of UIDs."""
    users_file = PAYLOAD_DIR / "users.csv"
    if not users_file.exists():
        raise FileNotFoundError(f"Users CSV file not found: {users_file}")
    
    users = []
    with open(users_file, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            uid = row.get('uid', '').strip()
            if uid:
                users.append({
                    'uid': uid,
                    'mobile': row.get('mobile', '').strip(),
                    'email': row.get('email', '').strip()
                })
    
    return users


def is_successful_response(response):
    """Check if response is successful (200 OK with empty warnings and errors)."""
    if response.status_code != 200:
        return False
    
    try:
        response_json = response.json()
        warnings = response_json.get('warnings', [])
        errors = response_json.get('errors', [])
        
        # Success: 200 OK with empty warnings and errors arrays
        return len(warnings) == 0 and len(errors) == 0
    except (json.JSONDecodeError, ValueError, AttributeError):
        return False


def get_coupons_for_user(uid, logger):
    """Get coupons for a user by UID."""
    headers = load_headers()
    
    # Set query parameters
    params = {
        'issuedToIds': uid
    }
    
    logger.info(f"Getting coupons for UID: {uid}")
    
    # Log request details
    log_request(logger, "GET", GET_COUPONS_URL, headers=headers, params=params)
    
    try:
        response = requests.get(GET_COUPONS_URL, headers=headers, params=params)
        
        # Log response details
        log_response(logger, response, include_body=True)
        
        response.raise_for_status()
        return response
    except requests.exceptions.RequestException as e:
        error_msg = f"Error getting coupons for UID {uid}: {e}"
        logger.error(error_msg)
        if hasattr(e, 'response') and e.response is not None:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise


def main():
    """Main function to get coupons for all users."""
    # Set up logging
    logger, log_file = setup_logging()
    logger.info("=" * 80)
    logger.info("Starting coupon retrieval process for users")
    logger.info("=" * 80)
    
    print("Running...")
    print(f"Detailed logs: {log_file}")
    
    # Step 1: Read users from CSV
    print("Reading users from CSV...")
    try:
        users = read_users_from_csv()
        logger.info(f"Found {len(users)} user(s) in CSV")
        print(f"Found {len(users)} user(s) in CSV")
    except Exception as e:
        error_msg = f"Failed to read users from CSV: {e}"
        logger.error(error_msg)
        print(f"ERROR: {error_msg}", file=sys.stderr)
        sys.exit(1)
    
    if not users:
        warning_msg = "Warning: No users found in CSV file"
        logger.warning(warning_msg)
        print(f"ERROR: {warning_msg}", file=sys.stderr)
        sys.exit(1)
    
    # Step 2: Get coupons for all users
    print(f"Getting coupons for {len(users)} user(s)...")
    successful = 0
    failed = 0
    
    for user in users:
        uid = user['uid']
        mobile = user.get('mobile', 'N/A')
        logger.info(f"Processing UID: {uid} (Mobile: {mobile})")
        
        try:
            response = get_coupons_for_user(uid, logger)
            
            # Check if response is successful (200 OK with empty warnings and errors)
            if is_successful_response(response):
                logger.info(f"Successfully retrieved coupons for UID: {uid}")
                successful += 1
            else:
                logger.warning(f"Response received but not successful for UID: {uid}")
                logger.warning(f"Response: {response.text[:200]}...")
                failed += 1
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to get coupons for UID {uid}: {e}")
            if hasattr(e, 'response') and e.response is not None:
                if is_successful_response(e.response):
                    logger.info(f"Successfully retrieved coupons for UID: {uid} (from exception response)")
                    successful += 1
                else:
                    failed += 1
            else:
                failed += 1
        except Exception as e:
            logger.error(f"Failed to get coupons for UID {uid}: {e}")
            failed += 1
    
    # Step 3: Summary
    summary = f"""
Summary:
  Total users: {len(users)}
  Successful: {successful}
  Failed: {failed}
"""
    logger.info("=" * 80)
    logger.info("PROCESS COMPLETED")
    logger.info(summary)
    logger.info("=" * 80)
    
    print("Completed!")
    print(f"  Successful: {successful}/{len(users)}")
    if failed > 0:
        print(f"  Failed: {failed}", file=sys.stderr)
    
    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()


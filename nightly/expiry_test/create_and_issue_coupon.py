#!/usr/bin/env python3
"""
Script to create a coupon series and issue coupons to users from CSV.
Uses payload files from the payload directory.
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
EXPIRY_DATE = "2026-02-03"
BASE_DIR = Path(__file__).parent
PAYLOAD_DIR = BASE_DIR / "payload"
OUTPUT_DIR = BASE_DIR / "output"
SERIES_CSV_FILE = OUTPUT_DIR / "series_list.csv"
COUPONS_CSV_FILE = OUTPUT_DIR / "coupons_issued.csv"
LOG_DIR = BASE_DIR / "log"

# API Endpoints
SERIES_CREATE_URL = "https://nightly.intouch.capillarytech.com/v2/coupon/series"
COUPON_ISSUE_URL = "https://crm-nightly-new.cc.capillarytech.com/v2/coupon/issue?format=json"


def setup_logging():
    """Set up logging to file only (detailed logs)."""
    # Create log directory if it doesn't exist
    LOG_DIR.mkdir(exist_ok=True)
    
    # Create log filename with date
    log_date = datetime.now().strftime("%Y-%m-%d")
    log_file = LOG_DIR / f"log_{log_date}.log"
    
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


def log_request(logger, method, url, headers=None, payload=None):
    """Log HTTP request details."""
    logger.info("=" * 80)
    logger.info(f"REQUEST: {method} {url}")
    logger.info("-" * 80)
    
    if headers:
        # Mask sensitive headers for security
        safe_headers = {}
        for key, value in headers.items():
            if key.lower() in ['authorization', 'x-api-key', 'api-key']:
                safe_headers[key] = "***MASKED***"
            else:
                safe_headers[key] = value
        logger.info(f"Headers: {json.dumps(safe_headers, indent=2)}")
    
    if payload:
        logger.info(f"Payload: {json.dumps(payload, indent=2)}")
    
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


def get_current_timestamp():
    """Get current timestamp as epoch (Unix timestamp)."""
    return int(datetime.now().timestamp())


def load_json_file(file_path, replace_placeholders=None):
    """Load JSON file and return parsed data.
    
    Args:
        file_path: Path to JSON file
        replace_placeholders: Optional dict of placeholder replacements to apply before parsing
    """
    with open(file_path, 'r') as f:
        content = f.read()
    
    if replace_placeholders:
        for placeholder, value in replace_placeholders.items():
            content = content.replace(placeholder, str(value))
    
    return json.loads(content)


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
    """Load request headers and replace auth placeholder."""
    headers_file = PAYLOAD_DIR / "req_headers.json"
    if not headers_file.exists():
        raise FileNotFoundError(f"Headers file not found: {headers_file}")
    
    auth_file = PAYLOAD_DIR / "basic_auth.txt"
    if not auth_file.exists():
        raise FileNotFoundError(f"Auth file not found: {auth_file}")
    
    basic_auth = load_text_file(auth_file)
    headers = load_json_with_replacements(headers_file, {"{{basicAuth}}": basic_auth})
    return headers


def create_series(expiry_date, current_time, logger):
    """Create a coupon series."""
    series_payload_file = PAYLOAD_DIR / "series_create.json"
    if not series_payload_file.exists():
        raise FileNotFoundError(f"Series payload file not found: {series_payload_file}")
    
    headers = load_headers()
    
    # Load and replace placeholders
    payload = load_json_with_replacements(series_payload_file, {
        "{{expiryDate}}": expiry_date,
        "{{now}}": current_time
    })
    
    logger.info(f"Creating coupon series with expiry date: {expiry_date}, timestamp: {current_time}")
    
    # Log request details
    log_request(logger, "POST", SERIES_CREATE_URL, headers=headers, payload=payload)
    
    try:
        response = requests.post(SERIES_CREATE_URL, headers=headers, json=payload)
        
        # Log response details
        log_response(logger, response, include_body=True)
        
        response.raise_for_status()
        response_text = response.text
        return response_text
    except requests.exceptions.RequestException as e:
        error_msg = f"Error creating series: {e}"
        logger.error(error_msg)
        if hasattr(e, 'response') and e.response is not None:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise


def extract_series_info(response_text, logger):
    """Extract series information fields from JSON response."""
    try:
        response_json = json.loads(response_text.strip())
        if isinstance(response_json, dict):
            series_id = response_json.get('id')
            description = response_json.get('description', '')
            org_id = response_json.get('orgId', '')
            valid_till_date = response_json.get('validTillDate', '')
            valid_till_date_time = response_json.get('validTillDateTime', '')
            return series_id, description, org_id, valid_till_date, valid_till_date_time
        logger.warning(f"Response is not a dictionary: {response_text}")
        return None, None, None, None, None
    except json.JSONDecodeError as e:
        logger.error(f"Response is not valid JSON: {e}")
        logger.error(f"Response text: {response_text[:500]}...")
        return None, None, None, None, None


def save_series_to_csv(series_id, description, org_id, valid_till_date, valid_till_date_time, csv_file):
    """Save series information to CSV file."""
    # Create output directory if it doesn't exist
    csv_file.parent.mkdir(exist_ok=True)
    
    file_exists = csv_file.exists()
    
    with open(csv_file, 'a', newline='') as f:
        writer = csv.writer(f)
        
        # Write header if file is new
        if not file_exists:
            writer.writerow(['orgId', 'seriesId', 'description', 'validTillDate', 'validTillDateTime', 'createdOn'])
        
        # Write series data in the specified order
        created_on = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        writer.writerow([org_id, series_id, description, valid_till_date, valid_till_date_time, created_on])


def extract_coupon_details(response_text, response_headers=None):
    """Extract coupon details from coupon issue response.
    
    Returns: (orgId, seriesId, code, userId, validTill) or None if extraction fails
    """
    try:
        response_json = json.loads(response_text.strip())
        if not isinstance(response_json, dict):
            return None
        
        # Extract fields from response body
        code = response_json.get('code', '')
        series_id = response_json.get('seriesId', '')
        valid_till = response_json.get('validTill', '')
        
        # Extract orgId from response headers or body
        org_id = ''
        if response_headers:
            org_id = response_headers.get('org_id', '')
        if not org_id:
            org_id = response_json.get('orgId', '')
        
        # Extract userId from customer.id
        user_id = ''
        customer = response_json.get('customer', {})
        if isinstance(customer, dict):
            user_id = customer.get('id', '')
        
        return org_id, series_id, code, user_id, valid_till
    except (json.JSONDecodeError, ValueError, AttributeError, KeyError) as e:
        return None


def save_coupon_to_csv(org_id, series_id, code, user_id, valid_till, issued_date, csv_file):
    """Save coupon issuance details to CSV file."""
    # Create output directory if it doesn't exist
    csv_file.parent.mkdir(exist_ok=True)
    
    file_exists = csv_file.exists()
    
    with open(csv_file, 'a', newline='') as f:
        writer = csv.writer(f)
        
        # Write header if file is new
        if not file_exists:
            writer.writerow(['orgId', 'seriesId', 'code', 'userId', 'validTill', 'issuedDate'])
        
        # Write coupon data
        writer.writerow([org_id, series_id, code, user_id, valid_till, issued_date])


def read_users_from_csv():
    """Read users from CSV file and return list of mobile numbers."""
    users_file = PAYLOAD_DIR / "users.csv"
    if not users_file.exists():
        raise FileNotFoundError(f"Users CSV file not found: {users_file}")
    
    users = []
    with open(users_file, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            mobile = row.get('mobile', '').strip()
            if mobile:
                users.append({
                    'mobile': mobile,
                    'uid': row.get('uid', '').strip(),
                    'email': row.get('email', '').strip()
                })
    
    return users


def has_coupon_code(response_text):
    """Check if response contains a coupon code."""
    try:
        response_json = json.loads(response_text.strip())
        if isinstance(response_json, dict):
            code = response_json.get('code', '')
            return bool(code and code.strip())
        return False
    except (json.JSONDecodeError, ValueError, AttributeError):
        return False


def issue_coupon(series_id, mobile, logger):
    """Issue a coupon to a mobile number."""
    coupon_issue_file = PAYLOAD_DIR / "coupon_issue.json"
    if not coupon_issue_file.exists():
        raise FileNotFoundError(f"Coupon issue payload file not found: {coupon_issue_file}")
    
    headers = load_headers()
    
    # Load and replace placeholders (handles both string and numeric placeholders)
    payload = load_json_with_replacements(coupon_issue_file, {
        "{{seriesId}}": series_id,
        "{{mobile}}": mobile
    })
    
    logger.info(f"Issuing coupon to mobile: {mobile}, series_id: {series_id}")
    
    # Log request details
    log_request(logger, "POST", COUPON_ISSUE_URL, headers=headers, payload=payload)
    
    try:
        response = requests.post(COUPON_ISSUE_URL, headers=headers, json=payload)
        
        # Log response details
        log_response(logger, response, include_body=True)
        
        response.raise_for_status()
        # Return response text and headers for coupon details extraction
        return response.text, dict(response.headers)
    except requests.exceptions.RequestException as e:
        error_msg = f"Error issuing coupon to {mobile}: {e}"
        logger.error(error_msg)
        if hasattr(e, 'response') and e.response is not None:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise


def main():
    """Main function to create series and issue coupons to all users."""
    # Set up logging
    logger, log_file = setup_logging()
    logger.info("=" * 80)
    logger.info("Starting coupon series creation and coupon issuance process")
    logger.info("=" * 80)
    
    print("Running...")
    print(f"Detailed logs: {log_file}")
    
    # Step 1: Create coupon series
    print("Creating coupon series...")
    current_time = get_current_timestamp()
    try:
        series_response = create_series(EXPIRY_DATE, current_time, logger)
    except Exception as e:
        error_msg = f"Failed to create series: {e}"
        logger.error(error_msg)
        print(f"ERROR: {error_msg}", file=sys.stderr)
        sys.exit(1)
    
    # Step 2: Extract series information
    series_id, description, org_id, valid_till_date, valid_till_date_time = extract_series_info(series_response, logger)
    if not series_id:
        error_msg = "Error: Could not extract series ID from response"
        logger.error(error_msg)
        print(f"ERROR: {error_msg}", file=sys.stderr)
        sys.exit(1)
    
    logger.info(f"Extracted Series ID: {series_id}")
    logger.info(f"Series Description: {description}")
    logger.info(f"Org ID: {org_id}")
    logger.info(f"Valid Till Date: {valid_till_date}")
    logger.info(f"Valid Till Date Time: {valid_till_date_time}")
    
    # Step 2.5: Save series to CSV
    try:
        save_series_to_csv(series_id, description, org_id, valid_till_date, valid_till_date_time, SERIES_CSV_FILE)
        logger.info(f"Saved series to CSV: {SERIES_CSV_FILE}")
    except Exception as e:
        warning_msg = f"Warning: Failed to save series to CSV: {e}"
        logger.warning(warning_msg)
    
    # Step 3: Read users from CSV
    try:
        users = read_users_from_csv()
        logger.info(f"Found {len(users)} user(s) in CSV")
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
    
    # Step 4: Issue coupons to all users
    print(f"Issuing coupons to {len(users)} user(s)...")
    successful = 0
    failed = 0
    
    for user in users:
        mobile = user['mobile']
        logger.info(f"Issuing coupon to mobile: {mobile} (UID: {user.get('uid', 'N/A')})")
        
        try:
            issue_response_text, issue_response_headers = issue_coupon(series_id, mobile, logger)
            
            # Only count as successful if coupon code is present in response
            if has_coupon_code(issue_response_text):
                # Extract coupon details
                coupon_details = extract_coupon_details(issue_response_text, issue_response_headers)
                
                if coupon_details:
                    org_id, coupon_series_id, code, user_id, valid_till = coupon_details
                    coupon_code = code if code else 'N/A'
                    logger.info(f"Successfully issued coupon to {mobile}, code: {coupon_code}")
                    
                    # Save coupon details to CSV
                    try:
                        issued_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        save_coupon_to_csv(org_id, coupon_series_id, code, user_id, valid_till, issued_date, COUPONS_CSV_FILE)
                        logger.info(f"Saved coupon details to CSV: {COUPONS_CSV_FILE}")
                    except Exception as e:
                        logger.warning(f"Failed to save coupon details to CSV: {e}")
                    
                    successful += 1
                else:
                    logger.warning(f"Could not extract coupon details from response for {mobile}")
                    failed += 1
            else:
                logger.warning(f"Response received but no coupon code found for {mobile}")
                logger.warning(f"Response: {issue_response_text[:200]}...")
                failed += 1
        except Exception as e:
            logger.error(f"Failed to issue coupon to {mobile}: {e}")
            failed += 1
    
    # Step 5: Summary
    summary = f"""
Summary:
  Series ID: {series_id}
  Total users: {len(users)}
  Successful: {successful}
  Failed: {failed}
"""
    logger.info("=" * 80)
    logger.info("PROCESS COMPLETED")
    logger.info(summary)
    logger.info("=" * 80)
    
    print("Completed!")
    print(f"  Series ID: {series_id}")
    print(f"  Successful: {successful}/{len(users)}")
    if failed > 0:
        print(f"  Failed: {failed}", file=sys.stderr)
    
    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()

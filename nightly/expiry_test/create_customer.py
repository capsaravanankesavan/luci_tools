#!/usr/bin/env python3
"""
Script to create a customer using payload from the payload directory.
Reads the last mobile number from customers.csv, increments it by 1, and creates a new customer.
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
OUTPUT_DIR = BASE_DIR / "output"
CUSTOMERS_CSV_FILE = OUTPUT_DIR / "customers.csv"
LOG_DIR = BASE_DIR / "log"

# API Endpoints
CUSTOMER_CREATE_URL = "https://nightly.intouch.capillarytech.com/v2/customers"


def setup_logging():
    """Set up logging to file only (detailed logs)."""
    # Create log directory if it doesn't exist
    LOG_DIR.mkdir(exist_ok=True)
    
    # Create log filename with date
    log_date = datetime.now().strftime("%Y-%m-%d")
    log_file = LOG_DIR / f"log_customer_{log_date}.log"
    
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
    # Add Accept header as shown in curl
    headers['Accept'] = 'application/json'
    return headers


def get_last_mobile_number(logger):
    """Read the last mobile number from customers.csv and increment by 1."""
    if not CUSTOMERS_CSV_FILE.exists():
        # If file doesn't exist, start with a default number
        logger.warning(f"Customers CSV file not found: {CUSTOMERS_CSV_FILE}. Starting with mobile: 9740400000")
        return "9740400000"
    
    try:
        with open(CUSTOMERS_CSV_FILE, 'r') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            
            if not rows:
                logger.warning("No existing customers found. Starting with mobile: 9740400000")
                return "9740400000"
            
            # Get the last row's mobile number
            last_mobile = rows[-1].get('mobile', '').strip()
            if not last_mobile:
                logger.warning("Last row has no mobile number. Starting with mobile: 9740400000")
                return "9740400000"
            
            # Convert to integer, increment, and convert back to string
            try:
                mobile_int = int(last_mobile)
                new_mobile = str(mobile_int + 1)
                logger.info(f"Last mobile number: {last_mobile}, new mobile number: {new_mobile}")
                return new_mobile
            except ValueError:
                logger.error(f"Invalid mobile number format: {last_mobile}")
                raise
                
    except Exception as e:
        logger.error(f"Error reading customers CSV: {e}")
        raise


def create_customer(mobile, logger):
    """Create a customer."""
    customer_payload_file = PAYLOAD_DIR / "customer_add.json"
    if not customer_payload_file.exists():
        raise FileNotFoundError(f"Customer payload file not found: {customer_payload_file}")
    
    headers = load_headers()
    
    # Load and replace placeholders
    payload = load_json_with_replacements(customer_payload_file, {
        "{{mobile}}": mobile
    })
    
    logger.info(f"Creating customer with mobile: {mobile}")
    
    # Log request details
    log_request(logger, "POST", CUSTOMER_CREATE_URL, headers=headers, payload=payload)
    
    try:
        response = requests.post(CUSTOMER_CREATE_URL, headers=headers, json=payload)
        
        # Log response details
        log_response(logger, response, include_body=True)
        
        response.raise_for_status()
        return response.text, dict(response.headers)
    except requests.exceptions.RequestException as e:
        error_msg = f"Error creating customer: {e}"
        logger.error(error_msg)
        if hasattr(e, 'response') and e.response is not None:
            logger.error(f"Response status: {e.response.status_code}")
            logger.error(f"Response body: {e.response.text}")
        raise


def extract_customer_details(response_text, mobile):
    """Extract customer details from response.
    
    Args:
        response_text: Response text from API
        mobile: Mobile number used in the request (used as fallback)
    
    Returns: (userId, mobile, email) or None if extraction fails
    """
    try:
        response_json = json.loads(response_text.strip())
        if not isinstance(response_json, dict):
            return None
        
        # Extract userId from createdId field (primary field in successful response)
        user_id = response_json.get('createdId', '')
        
        # Fallback: try other locations if createdId not found
        if not user_id:
            profiles = response_json.get('profiles', [])
            if profiles and isinstance(profiles, list) and len(profiles) > 0:
                user_id = profiles[0].get('userId', '')
        
        if not user_id:
            user_id = response_json.get('id', '')
        
        # Response doesn't contain mobile/email, use the ones from request
        # Email format is consistent: {mobile}@captest.com
        email = f"{mobile}@captest.com"
        
        return user_id, mobile, email
    except (json.JSONDecodeError, ValueError, AttributeError, KeyError) as e:
        return None


def save_customer_to_csv(user_id, mobile, email, csv_file):
    """Save customer details to CSV file."""
    # Create output directory if it doesn't exist
    csv_file.parent.mkdir(exist_ok=True)
    
    file_exists = csv_file.exists()
    
    with open(csv_file, 'a', newline='') as f:
        writer = csv.writer(f)
        
        # Write header if file is new
        if not file_exists:
            writer.writerow(['userId', 'mobile', 'email'])
        
        # Write customer data
        writer.writerow([user_id, mobile, email])


def main():
    """Main function to create a customer."""
    # Set up logging
    logger, log_file = setup_logging()
    logger.info("=" * 80)
    logger.info("Starting customer creation process")
    logger.info("=" * 80)
    
    print("Running...")
    print(f"Detailed logs: {log_file}")
    
    # Step 1: Get next mobile number
    print("Getting next mobile number...")
    try:
        mobile = get_last_mobile_number(logger)
        logger.info(f"Using mobile number: {mobile}")
        print(f"Creating customer with mobile: {mobile}")
    except Exception as e:
        error_msg = f"Failed to get mobile number: {e}"
        logger.error(error_msg)
        print(f"ERROR: {error_msg}", file=sys.stderr)
        sys.exit(1)
    
    # Step 2: Create customer
    print("Creating customer...")
    try:
        customer_response_text, customer_response_headers = create_customer(mobile, logger)
    except Exception as e:
        error_msg = f"Failed to create customer: {e}"
        logger.error(error_msg)
        print(f"ERROR: {error_msg}", file=sys.stderr)
        sys.exit(1)
    
    # Step 3: Extract customer details
    customer_details = extract_customer_details(customer_response_text, mobile)
    if not customer_details or not customer_details[0]:
        error_msg = "Error: Could not extract customer ID from response"
        logger.error(error_msg)
        print(f"ERROR: {error_msg}", file=sys.stderr)
        sys.exit(1)
    
    user_id, final_mobile, final_email = customer_details
    logger.info(f"Extracted User ID (createdId): {user_id}")
    logger.info(f"Mobile: {final_mobile}")
    logger.info(f"Email: {final_email}")
    
    # Step 4: Save customer to CSV
    try:
        save_customer_to_csv(user_id, final_mobile, final_email, CUSTOMERS_CSV_FILE)
        logger.info(f"Saved customer to CSV: {CUSTOMERS_CSV_FILE}")
        print(f"Customer created successfully!")
        print(f"  User ID: {user_id}")
        print(f"  Mobile: {final_mobile}")
        print(f"  Email: {final_email}")
    except Exception as e:
        warning_msg = f"Warning: Failed to save customer to CSV: {e}"
        logger.warning(warning_msg)
        print(f"WARNING: {warning_msg}", file=sys.stderr)
    
    logger.info("=" * 80)
    logger.info("PROCESS COMPLETED")
    logger.info("=" * 80)
    print("Completed!")


if __name__ == "__main__":
    main()


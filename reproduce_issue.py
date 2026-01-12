import requests
import json

def test_emergency_contact_creation():
    url = 'http://localhost:8000/api/v1/emergency-contacts/employee/67ff24dd-302a-4cf6-84de-51629645992f'
    headers = {
        'accept': 'application/json',
        'Content-Type': 'application/json'
    }
    data = {
        "emergency_contact_name": "Hariyappa Poojari",
        "emergency_contact_phone": "+919987233867",
        "emergency_contact_relation": "Father"
    }

    print(f"Sending request to {url}...")
    try:
        response = requests.post(url, headers=headers, data=json.dumps(data))
        print(f"Status Code: {response.status_code}")
        print("Response Body:")
        print(json.dumps(response.json(), indent=2))
        
        if response.status_code in [200, 201]:
            resp_json = response.json()
            if (resp_json.get('contact_name') == "Hariyappa Poojari" and 
                resp_json.get('mobile_number') == "+919987233867" and
                resp_json.get('relation') == "Father"):
                print("\nSUCCESS: All fields mapped correctly!")
            else:
                print("\nFAILURE: Fields did NOT map correctly.")
        else:
            print(f"\nFAILURE: Received unexpected status code {response.status_code}")
            
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == "__main__":
    test_emergency_contact_creation()

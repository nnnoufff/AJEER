"""External integrations — Member 4. All of them live in the gateway and all are MOCKED.

  tajeer.py   TGA unified rental contract: create when the office accepts a booking, close at the end
  payment.py  payment provider: charge at booking and for the return report, refund a rejected booking

Each adapter returns fixed responses through the same interface a real integration would use,
so a real client can replace the body of each function later without touching the callers.
No real API is called anywhere in AJEER. Real Tajeer access needs a commercial registration and a TGA licence.
"""

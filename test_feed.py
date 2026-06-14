#!/usr/bin/env python
"""Test script to verify RSS feed GUID fix"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'djangoblog.settings')
django.setup()

from django.test import Client

client = Client()
response = client.get('/feed/')

print("Status Code:", response.status_code)
print("\nContent-Type:", response.get('Content-Type'))
print("\n" + "="*80)
print("RSS Feed XML Output:")
print("="*80)

content = response.content.decode('utf-8')
print(content)

# Check for guid elements
if '<guid>' in content:
    print("\n" + "="*80)
    print("✓ SUCCESS: <guid> elements found in RSS feed!")
    print("="*80)

    # Extract and display guid elements
    import re
    guids = re.findall(r'<guid[^>]*>(.*?)</guid>', content)
    print(f"\nFound {len(guids)} GUID(s):")
    for i, guid in enumerate(guids, 1):
        print(f"  {i}. {guid}")
else:
    print("\n" + "="*80)
    print("✗ FAILURE: No <guid> elements found in RSS feed!")
    print("="*80)

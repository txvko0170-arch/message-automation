"""Core business logic, independent from the GUI.

Modules
-------
models      data classes shared by all layers
storage     small JSON persistence helpers
contacts    contact repository (CRUD, de-duplication, consent)
importers   CSV / Excel file readers
phone       phone number normalization and validation
security    encrypted storage of the bot token
transport   abstract channel interface (Rubika today, others later)
rubika      Rubika Bot API client
engine      background campaign engine with rate limiting
connection  connection state and authentication
logs        operation log service
"""

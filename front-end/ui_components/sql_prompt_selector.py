# file: sql_prompt_selector.py

import httpx
from nicegui import ui, app

class SqlPromptSelector:
    """
    A UI component that fetches, displays, and allows selection of SQL prompts.
    """
    def __init__(self, prompts: dict):
        self.prompts = prompts
        self.build_ui()

    @classmethod
    async def create(cls):
        fetched_prompts = {}
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get('http://back-end:8000/api/sql-gen-prompts')
                response.raise_for_status()
                fetched_prompts = response.json()
        except httpx.RequestError as e:
            ui.notify(f"Could not connect to the API: {e}", color='negative')

        # IMPORTANT: Using a new storage key for SQL prompts
        app.storage.client.setdefault('selected_sql_prompt_id', None)
        
        return cls(prompts=fetched_prompts)

    def build_ui(self):
        """Builds the UI elements based on the provided prompts."""
        with ui.column().classes('w-full'):
            if not self.prompts:
                ui.label('No SQL prompts found.').classes('mx-auto text-gray-500')
                return

            ui.label('Select an existing prompt:').classes('mb-2 font-semibold')
            
            radio_options = {int(id): f"Prompt ID: {id}" for id in self.prompts.keys()}
            ui.radio(radio_options, value=None) \
              .bind_value(app.storage.client, 'selected_sql_prompt_id') # Bound to new key

            ui.label('Review prompt details:').classes('mt-4 mb-2 font-semibold')
            
            with ui.list().props('bordered separator').classes('w-full rounded-lg'):
                for id, prompt in self.prompts.items():
                    with ui.expansion(f"Prompt ID: {id}", icon='code').classes('w-full'):
                        with ui.card():
                            with ui.card_section():
                                ui.markdown(f"**Prompt Text:**\n\n---\n\n{prompt}")
import httpx
from nicegui import ui, app

class DescrPromptSelector:
    """
    A UI component that fetches, displays, and allows selection of prompts.
    The selected prompt's ID is saved to app.storage.client.
    """
    def __init__(self, prompts: dict):
        """
        A simple, synchronous constructor that builds the UI from data.
        """
        self.prompts = prompts
        self.build_ui()

    @classmethod
    async def create(cls):
        """
        The async factory. It fetches data, initializes storage, and returns
        a fully populated instance of the class.
        """
        fetched_prompts = {} # Default to an empty dict
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get('http://back-end:8000/api/descr-gen-prompts')
                response.raise_for_status()
                fetched_prompts = response.json()
        except httpx.RequestError as e:
            ui.notify(f"Could not connect to the API: {e}", color='negative')

        # Initialize the storage key with a default value (None) if it doesn't exist.
        app.storage.client.setdefault('selected_prompt_id', None)
        
        # Create an instance, passing the fetched data to the constructor
        return cls(prompts=fetched_prompts)

    def build_ui(self):
        """Builds the UI elements based on the provided prompts."""
        with ui.column().classes('w-full'):
            if not self.prompts:
                ui.label('No description prompts found.').classes('mx-auto text-gray-500')
                return

            ui.label('Select an existing prompt:').classes('mb-2 font-semibold')
            
            # 1. Create a radio group for selection.
            # The options are a dictionary of {value: label}.
            # The value of the radio group is bound to the client's storage.
            radio_options = {int(id): f"Prompt ID: {id}" for id in self.prompts.keys()}
            ui.radio(radio_options, value=None) \
              .bind_value(app.storage.client, 'selected_prompt_id')

            ui.label('Review prompt details:').classes('mt-4 mb-2 font-semibold')
            
            # 2. Keep the expansion list for viewing the full text.
            with ui.list().props('bordered separator').classes('w-full rounded-lg'):
                for id, prompt in self.prompts.items():
                    with ui.expansion(f"Prompt ID: {id}", icon='description').classes('w-full'):
                        with ui.card():
                            with ui.card_section():
                                ui.markdown(f"**Prompt Text:**\n\n---\n\n{prompt}")
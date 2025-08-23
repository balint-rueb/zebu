import httpx
from nicegui import app, ui

class PromptSelector:
    """
    A UI component that fetches and displays description generation prompts
    from the backend API.
    """
    def __init__(self):
        """Initializes the component and triggers the data fetching."""
        self.prompts = []
        # This container will hold the spinner and later the list of prompts.
        self.container = ui.column().classes('w-full')
        # When the app starts (or a new client connects), fetch the prompts.
        self.fetch_prompts()

    async def fetch_prompts(self):
        """
        Fetches prompts from the backend API and updates the UI.
        """
        with self.container:
            # Show a spinner while waiting for the API response.
            spinner = ui.spinner(size='lg').classes('mx-auto')

        try:
            # Make an async request to the backend.
            # Replace the URL with your actual API endpoint.
            async with httpx.AsyncClient() as client:
                response = await client.get('http://back-end:8000/api/get-descr-gen-prompts')
                response.raise_for_status()  # Raise an exception for bad responses (4xx or 5xx)
                self.prompts = response.json()
        except httpx.RequestError as e:
            ui.notify(f"Could not connect to the API: {e}", color='negative')
            self.prompts = [] # Ensure prompts list is empty on error
        finally:
            # Always remove the spinner and update the UI.
            spinner.delete()
            self.update_ui()

    def update_ui(self):
        """Clears and rebuilds the UI with the fetched prompts."""
        self.container.clear()
        with self.container:
            if not self.prompts:
                ui.label('No description prompts found.').classes('mx-auto text-gray-500')
                return

            ui.label('Select an existing prompt or create a new one.').classes('mb-2')
            # Create a list for better visual grouping.
            with ui.list().props('bordered separator').classes('w-full rounded-lg'):
                # Create an expandable section for each prompt.
                for prompt in self.prompts:
                    with ui.expansion(f"Prompt ID: {prompt['id']}", icon='description').classes('w-full'):
                        with ui.card():
                            with ui.card_section():
                                # Use ui.markdown to correctly render the prompt text.
                                ui.markdown(f"**Prompt Text:**\n\n---\n\n{prompt['prompt_text']}")
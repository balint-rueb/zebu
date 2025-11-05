import httpx
import asyncio
from nicegui import ui, app

class DescrPromptSelector:
    """
    This version correctly handles the UI context when
    updating from a background task.
    """
    
    def __init__(self):
        """
        A synchronous constructor that sets up a content container and
        a timer to check for changes. It does NOT fetch data.
        """
        app.storage.client.setdefault('selected_prompt_id', None)
        
        # This container "remembers" which client it belongs to.
        # We will use it to re-enter the correct UI context.
        self.content_container = ui.column().classes('w-full')
        
        self.current_method_id = app.storage.client.get('description_generation_method_id')
        
        # Start the initial fetch
        asyncio.create_task(self.fetch_and_build_ui(self.current_method_id))
        
        # Start a timer to poll for changes
        ui.timer(0.5, self.check_for_change, active=True)

    def check_for_change(self):
        """
        This function is called by the ui.timer.
        It checks if the method ID in storage has changed.
        """
        new_method_id = app.storage.client.get('description_generation_method_id')
        
        if new_method_id != self.current_method_id:
            self.current_method_id = new_method_id
            # Trigger a NEW async API call and UI rebuild
            asyncio.create_task(self.fetch_and_build_ui(new_method_id))

    async def fetch_and_build_ui(self, method_id: int | None):
        """
        Fetches new data based on the method_id and rebuilds the UI
        by entering the component's context.
        """
        
        # --- FIX 1: Enter the context BEFORE touching UI ---
        with self.content_container:
            # Now it's safe to clear and access client storage
            self.content_container.clear()
            app.storage.client['selected_prompt_id'] = None

            # Show spinner
            with ui.row().classes('w-full justify-center p-4'):
                ui.spinner(color='primary')
                ui.label('Loading prompts...').classes('ml-2')
        
        # --- The API call happens OUTSIDE the context (which is good) ---
        url = 'http://back-end:8000/api/descr-gen-prompts'
        if method_id is not None:
            url += f'?method_id={method_id}'
        
        fetched_prompts = {}
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url)
                response.raise_for_status()
                fetched_prompts = response.json()
        except httpx.RequestError as e:
            # --- FIX 2: Re-enter context to show notification ---
            with self.content_container:
                ui.notify(f"Could not load prompts: {e}", color='negative')
                self.content_container.clear() # Clear spinner on error
            return # Stop if the API failed

        # --- FIX 3: Re-enter context to build the final UI ---
        with self.content_container:
            self.content_container.clear() # Clear the spinner
            # This function now runs safely inside the context
            self.build_ui(fetched_prompts)


    def build_ui(self, prompts: dict):
        """
        Builds the UI elements.
        This function no longer needs its own 'with' block,
        as it's now called from within a context.
        """
        # (The 'with self.content_container:' was removed from here)
        
        if not prompts:
            ui.label('No compatible description prompts found for this method.') \
              .classes('mx-auto text-gray-500')
            return

        ui.label('Select an existing prompt:').classes('mb-2 font-semibold')
        
        # This is safe because we are inside the context
        radio_options = {int(id): f"Prompt ID: {id}" for id in prompts.keys()}
        ui.radio(radio_options, value=None) \
          .bind_value(app.storage.client, 'selected_prompt_id')

        ui.label('Review prompt details:').classes('mt-4 mb-2 font-semibold')
        
        with ui.list().props('bordered separator').classes('w-full rounded-lg'):
            for id, prompt_text in prompts.items():
                with ui.expansion(f"Prompt ID: {id}", icon='description'):
                    with ui.card():
                        with ui.card_section():
                            ui.markdown(f"**Prompt Text:**\n\n---\n\n{prompt_text}")
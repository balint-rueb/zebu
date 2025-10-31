import asyncio
from typing import Callable
from nicegui import ui, app
from api_calls import generate_embeddings

class StageThree:
    def __init__(self, on_complete: Callable, on_back: Callable):
        self.on_complete = on_complete
        self.on_back = on_back

        ui.label('Stage 3: Embedding').classes('text-xl font-bold')
        ui.label('Enter a Hugging Face model name and click generate. Models can be found at https://huggingface.co/models?pipeline_tag=sentence-similarity&sort=downloads')

        with ui.card().classes('w-full mt-4 p-4'):
            self.model_input = ui.input(
                label='Embedding Model Name',
                placeholder='e.g., all-MiniLM-L6-v2',
                value="all-MiniLM-L6-v2"
            ).classes('w-full')
        
            self.generate_button = ui.button(
                'Generate Embeddings',
                on_click=self.handle_embedding_generation
            ).props('icon=hub')

        self.generate_button.bind_enabled_from(
            self.model_input, 'value',
            backward=lambda value: bool(value)
        )

        with ui.row().classes('w-full justify-end mt-4 gap-2'):
            ui.button('Back', on_click=self.on_back).props('flat')
            self.next_button = ui.button('Finish & Next', on_click=self.on_complete).props('color=primary')
            self.next_button.set_enabled(False)

    async def handle_embedding_generation(self):
        """Handles the embedding generation process."""
        # Disable the 'Finish & Next' button until the process completes
        self.next_button.set_enabled(False)

        # Disable UI elements during processing
        self.model_input.disable()
        self.generate_button.disable()

        notification = ui.notification(
            'Sending request to the backend...',
            spinner=True,
            timeout=None
        )

        try:
            self.config_id = app.storage.client.get('description_generation_config_id', -1)
            self.run = app.storage.client.get('run_id',-1)
            await generate_embeddings(self.model_input.value, self.config_id, self.run)

            # --- SUCCESS ---
            # This code only runs if generate_embeddings() completes without an exception.
            notification.message = f'Successfully generated embeddings with "{self.model_input.value}"!'
            notification.type = 'positive'
            
            self.next_button.set_enabled(True)
            ui.notify('You can now proceed to the next stage.', type='info')
            
            self.model_input.enable()
            self.generate_button.enable()

        except Exception as e:
            # --- FAILURE ---
            notification.message = f'An error occurred: {e}'
            notification.type = 'negative'
            
            self.model_input.enable()
            self.generate_button.enable()

        finally:
            # --- CLEANUP ---
            notification.spinner = False
            await asyncio.sleep(15)
            notification.dismiss()
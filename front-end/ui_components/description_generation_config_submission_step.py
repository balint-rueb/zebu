from typing import Callable
from nicegui import ui, app
from api_calls import submit_description_generation_config
import logging

# Set up logging
logger = logging.getLogger(__name__)

class DescriptionGenerationConfigSubmissionStep:
    def __init__(self, on_success: Callable):
        self.on_sucess = on_success
        self.build()

    def build(self):
        """Creates the UI elements for the submission step."""
        ui.button('Submit Configuration', on_click=self.handle_submit).classes('mt-4 bg-blue-600 text-white')
        self.result_label = ui.label('Submission result will appear here.').classes('mt-2')

    async def handle_submit(self):
        """Handles the API call and updates the UI."""
        self.result_label.set_text('Submitting configuration...')
        config_id = await submit_description_generation_config()
        if config_id is not None and config_id >= 0:
            self.result_label.set_text(f'✅ Success! Configuration ID: {config_id}')
            app.storage.client['description_generation_config_id'] = config_id
            self.on_sucess()
        elif config_id == -1:
            self.result_label.set_text('❌ Submission failed due to a request error.')
        elif config_id == -2:
            self.result_label.set_text('❌ Submission failed: Incomplete configuration. Please fill all required fields.')
        else:
            logger.error(f"Unexpected config_id returned: {config_id}")
            self.result_label.set_text('❌ Submission failed. Please check the logs.')
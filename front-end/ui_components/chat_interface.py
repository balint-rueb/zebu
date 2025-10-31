from nicegui import ui, app
import asyncio
from typing import List, Dict, Any
from api_calls import fetch_questions, submit_user_question
import logging
logger = logging.getLogger(__name__)


class ChatInterface:
    def __init__(self):
        """
        An enhanced chat interface that allows for typed queries, selection from predefined
        questions, and a full evaluation run of all predefined questions.
        """
        self.predefined_questions: Dict[int, str] = {}
        self.is_evaluating = False

        # The main container that will be populated after async initialization.
        self.container = ui.column().classes('w-full')
        with self.container:
            with ui.row().classes('w-full justify-center items-center p-8'):
                ui.spinner(size='lg', color='primary')
                ui.label('Loading Chat Interface...').classes('ml-4 text-lg')

        # Use a timer to run the async initialization method.
        ui.timer(0.1, self._initialize, once=True)

    async def _fetch_questions(self) -> Dict[int, str]:
        """
        Fetches predefined questions from the backend API.
        """
        return await fetch_questions()

    async def _initialize(self):
        """
        Asynchronously fetches data and builds the final UI.
        """
        self.predefined_questions = await self._fetch_questions()
        self.container.clear()  # Clear the loading indicator

        # Build the final UI inside the container
        with self.container:
            self._build_ui()

    def _build_ui(self):
        """Constructs the user interface for the chat components."""
        with ui.row().classes('w-full items-center gap-2'):
            # Dropdown for predefined questions
            self.question_select = ui.select(
                options=[q for q in self.predefined_questions.values()],
                label='Select a predefined question',
                on_change=self._handle_selection_change
            ).classes('flex-grow')

            # Button to run all questions sequentially
            self.eval_button = ui.button(
                'Run All Evaluations',
                on_click=self.run_all_evaluations,
                icon='checklist'
            ).props('outline')

        # Main chat area
        self.messages = ui.column().classes('w-full h-80 overflow-y-auto border-2 rounded-lg p-2 bg-gray-100 my-4')

        with ui.row().classes('w-full items-center'):
            # Text input for custom questions or selected ones
            self.text_input = ui.input(placeholder='Ask a question...').classes('flex-grow') \
                .on('keydown.enter', self.send_message)
            
            self.send_button = ui.button('Send', on_click=self.send_message, icon='send')

    def _handle_selection_change(self, event):
        """
        Called when a user selects a question from the dropdown.
        Updates the text input and clears the selection.
        """
        if event.value:
            self.text_input.set_value(event.value)
            self.question_select.set_value(None) # Clear selection

    async def send_message(self):
        """Handles sending a single message, whether typed or selected."""
        query = self.text_input.value
        logger.info(f"User query: {query}")
        if not query or self.is_evaluating:
            return

        ui.chat_message(query, sent=True, name='You').move(self.messages)
        self.text_input.set_value('')
        
        with self.messages:
            with ui.chat_message(sent=False, name='Zebu') as msg:
                with ui.row().classes('items-center'):
                    ui.spinner(size='sm')
                    ui.label('Thinking...')
        
        result = await submit_user_question(query, app.storage.client.get('sql_gen_config_id'))
        msg.clear()
        with msg:
            ui.markdown(f"Here are the results for: **{query}**\n\n{result}")


    async def run_all_evaluations(self):
        """Sequentially runs all predefined questions for system evaluation."""
        if self.is_evaluating:
            return
        
        self.is_evaluating = True
        self._toggle_ui_state(enabled=False)
        
        with self.messages:
            ui.badge('Starting Evaluation Run', color='accent').classes('w-full justify-center')

        for question in self.predefined_questions.values:
            # Display the question being asked
            ui.chat_message(question, sent=True, name='You (Evaluation)').move(self.messages)
            
            # Simulate thinking/response
            with self.messages:
                 with ui.chat_message(sent=False, name='Zebu') as msg:
                    ui.spinner(size='sm')
            await asyncio.sleep(1.5)
            msg.clear()
            with msg:
                ui.markdown(f"Evaluation results for: **{question}**")

            await asyncio.sleep(0.5) # Pause between questions
        
        with self.messages:
            ui.badge('Evaluation Run Complete', color='positive').classes('w-full justify-center')
            
        self.is_evaluating = False
        self._toggle_ui_state(enabled=True)
    
    def _toggle_ui_state(self, enabled: bool):
        """Disables or enables UI controls during evaluation."""
        self.text_input.set_enabled(enabled)
        self.send_button.set_enabled(enabled)
        self.question_select.set_enabled(enabled)
        self.eval_button.set_enabled(enabled)
        self.eval_button.props(f'loading={not enabled}')

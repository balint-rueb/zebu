from nicegui import ui, app
import asyncio
from typing import List, Dict, Any, Optional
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

        # State to track if the current input value came from a predefined question
        self.current_predefined_id: Optional[int] = None
        self.current_predefined_text: Optional[str] = None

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
        try:
            self.predefined_questions = await self._fetch_questions()
            logger.info(f"Fetched predefined questions: {self.predefined_questions}")
        except Exception as e:
            logger.error(f"Failed to fetch predefined questions: {e}")
            self.container.clear()
            with self.container:
                ui.label('Error: Could not load predefined questions.').classes('text-red-500')
            return

        self.container.clear()  # Clear the loading indicator

        # Build the final UI inside the container
        with self.container:
            self._build_ui()

    def _build_ui(self):
        """Constructs the user interface for the chat components."""
        with ui.row().classes('w-full items-center gap-2'):
            # Dropdown for predefined questions
            self.question_select = ui.select(
                options=list(self.predefined_questions.values()),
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
            self.text_input = ui.input(placeholder='Ask a question...') \
                .classes('flex-grow') \
                .on('keydown.enter', self.send_message) \
                .on('input', self._handle_text_input) # Track user edits
            
            self.send_button = ui.button('Send', on_click=self.send_message, icon='send')

    def _handle_selection_change(self, event):
        """
        Called when a user selects a question from the dropdown.
        Updates the text input and stores the corresponding ID.
        This function is protected against a feedback loop caused
        by programmatically clearing the selection.
        """
        # --- logs for debugging ---
        logger.info(f"Fetched predefined questions: {self.predefined_questions}")
        logger.info(f"Current predefined ID before selection change: {self.current_predefined_id}")
        logger.info(f"Current predefined text before selection change: {self.current_predefined_text}")
        logger.info(f"Event: {event}")
        logger.info(f"Selection changed: {event.value}")

        question_text = event.value


        # Only run the logic if the user selected a real value,
        # not when we programmatically reset the dropdown to None.
        if question_text:
            # Find the ID for the selected question text
            for q_id, q_text in self.predefined_questions.items():
                if q_text == question_text:
                    self.current_predefined_id = q_id
                    self.current_predefined_text = q_text
                    self.text_input.set_value(q_text)
                    logger.info(f"State updated: ID={q_id}, Text={q_text}")
                    break
            
            # Clearing the selection is safe. It will fire this
            # function again, but the 'if question_text:' check
            # at the top will be false, and state will be preserved.
            self.question_select.set_value(None)
        
        # If question_text was None (from the feedback loop), 
        # the function does nothing and the correct state is kept.

    def _handle_text_input(self):
        """
        Called on user input. Checks if the current text
        matches any predefined question and updates the state.
        
        This robustly handles cases where a user edits the text
        and then edits it *back* to a predefined question.
        """
        current_text = self.text_input.value
        
        # Look for a match in the predefined questions
        matched_id = None
        matched_text = None
        for q_id, q_text in self.predefined_questions.items():
            if q_text == current_text:
                matched_id = q_id
                matched_text = q_text
                break
        
        # Update the state based on the match
        self.current_predefined_id = matched_id
        self.current_predefined_text = matched_text

    async def send_message(self):
        """Handles sending a single message, whether typed or selected."""
        query = self.text_input.value
        logger.info(f"User query: {query}")
        if not query or self.is_evaluating:
            return

        # Check if the query is a predefined one that hasn't been modified
        question_id_to_send: Optional[int] = None
        if query == self.current_predefined_text:
            question_id_to_send = self.current_predefined_id

        # Clear input and state
        self.text_input.set_value('')
        self.current_predefined_id = None
        self.current_predefined_text = None

        ui.chat_message(query, sent=True, name='You').move(self.messages)
        
        with self.messages:
            with ui.chat_message(sent=False, name='Zebu') as msg:
                with ui.row().classes('items-center'):
                    ui.spinner(size='sm')
                    ui.label('Thinking...')
        
        # Get config ID from storage
        sql_gen_config_id = app.storage.client.get('sql_gen_config_id')
        if not sql_gen_config_id:
            logger.warning("sql_gen_config_id not found in app storage.")
            # Handle error appropriately, e.g., show a message
            msg.clear()
            with msg:
                ui.markdown("**Error:** Configuration ID not found. Cannot send message.")
            return

        try:
            # Pass the question_id (which is None if not predefined)
            result = await submit_user_question(
                question=query,
                sql_gen_config_id=sql_gen_config_id,
                question_id=question_id_to_send
            )
            
            msg.clear()
            with msg:
                # Format the result nicely. Assuming 'result' is the dict.
                # You might want to parse 'result' and display it more cleanly.
                formatted_result = f"Here are the results for: **{query}**\n\n```\n{result}\n```"
                ui.markdown(formatted_result)

        except Exception as e:
            logger.error(f"Error submitting question: {e}")
            msg.clear()
            with msg:
                ui.markdown(f"**Error:** Could not get a response. {e}")

    async def run_all_evaluations(self):
        """Sequentially runs all predefined questions for system evaluation."""
        if self.is_evaluating:
            return
        
        self.is_evaluating = True
        self._toggle_ui_state(enabled=False)
        
        sql_gen_config_id = app.storage.client.get('sql_gen_config_id')
        if not sql_gen_config_id:
            logger.error("Cannot run evaluations: sql_gen_config_id not found.")
            with self.messages:
                ui.badge('Evaluation Error: Missing Config ID', color='negative').classes('w-full justify-center')
            self.is_evaluating = False
            self._toggle_ui_state(enabled=True)
            return

        with self.messages:
            ui.badge('Starting Evaluation Run', color='accent').classes('w-full justify-center')

        # Iterate over items to get both ID and text
        for question_id, question_text in self.predefined_questions.items():
            # Display the question being asked
            ui.chat_message(question_text, sent=True, name='You (Evaluation)').move(self.messages)
            
            # Show thinking spinner
            with self.messages:
                 with ui.chat_message(sent=False, name='Zebu') as msg:
                    with ui.row().classes('items-center'):
                        ui.spinner(size='sm')
                        ui.label('Evaluating...')
            
            try:
                # Make the actual API call
                result = await submit_user_question(
                    question=question_text,
                    sql_gen_config_id=sql_gen_config_id,
                    question_id=question_id
                )
                
                msg.clear()
                with msg:
                    # Format the result nicely
                    formatted_result = f"Evaluation results for: **{question_text}** (ID: {question_id})\n\n```\n{result}\n```"
                    ui.markdown(formatted_result)

            except Exception as e:
                logger.error(f"Error during evaluation for QID {question_id}: {e}")
                msg.clear()
                with msg:
                    ui.markdown(f"**Error** for: **{question_text}**\n\n{e}")

            await asyncio.sleep(0.5)  # Pause between questions
        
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
        
        # Update loading prop for the button
        if not enabled:
            self.eval_button.props('loading')
        else:
            self.eval_button.props(remove='loading')
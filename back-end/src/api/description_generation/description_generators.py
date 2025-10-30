import abc
from typing import Any, Dict

from sqlalchemy.orm import Session

class DescriptionGenerator(abc.ABC):
    """
    An abstract base class for all description generation strategies.
    
    It ensures every generator is initialized with a config and
    can be called with the same set of parameters.
    """
    
    def __init__(self, config: GenerationConfig):
        """
        Initializes the generator with its specific configuration.
        """
        self.config = config

    @abc.abstractmethod
    def generate(self, 
                 json_schema: Dict[str, Any], 
                 db_session: Session, 
                 run_id: int):
        """
        The main method to generate and store descriptions.
        
        :param json_schema: The database schema to describe.
        :param db_session: The session to store results in.
        :param run_id: The ID for this experimental run.
        """
        pass
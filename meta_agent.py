# Copyright (c) Meta Platforms, Inc. and affiliates.

from agent.base_agent import AgentSystem
from agent.llm_withtools import chat_with_agent

class MetaAgent(AgentSystem):
    def forward(self, repo_path, eval_path, iterations_left=None):
        """
        A meta agent that recursively self-improves.

        Args:
            repo_path (str): The path to the repository.
            eval_path (str): The path to previously generated agents and their evaluation results.
            iterations_left (int, optional): The number of remaining iterations in which the meta agent will be invoked in future. Defaults to None.
        """
        instruction = f"Modify any part of the codebase at `{repo_path}`."
        instruction += (
            f" Prior agents and their evaluation results are available at `{eval_path}`."
            " Inspect the evaluation reports and task agent before editing."
            " Make a focused improvement to task_agent.py and, if useful, meta_agent.py."
            " Do not change datasets, scoring code, model backend, or credentials."
            " Use the provided tool JSON protocol to inspect and edit the repository."
            " Finish once the code change is made; the external loop will evaluate it."
        )

        new_msg_history = chat_with_agent(instruction, model=self.model, msg_history=[], logging=self.log, tools_available='all')

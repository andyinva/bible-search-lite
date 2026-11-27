#!/usr/bin/env python3
"""
verse_evaluator.py

Ask an AI questions about the verses showing in the Search Results
window of Bible Search Lite (the "Ask" button and the "Ask AI" page of
Window 1).

The verses on screen are sent to Claude (an AI model from Anthropic)
together with your question, and the answer is shown on the Ask AI
page.  You can then ask follow-up questions; each one carries the
earlier questions and answers with it, so the AI knows what "verse 16"
or "that word" refers to.  Verses whose boxes are checked are marked as
the FOCUS of the questions, and the rest are treated as context.  The
rest of the chapter can be added as context automatically.

This needs an API key from Anthropic, and each question costs a small
amount on that account.  Without a key the rest of the program works
exactly as before.

The classes, each with one job:

    ApiKeyStore       Keeps the API key in a small file in the user's
                      HOME folder, never in the project folder (which
                      is public on GitHub).
    ChapterSource     Reads whole chapters from the Bible database, for
                      the "include the whole chapter" option.
    ContextBuilder    Turns the verses on screen into the text that is
                      sent with the first question.
    Conversation      Remembers the questions and answers of one
                      back-and-forth about one set of verses.
    ClaudeClient      Sends a request over the internet and returns the
                      answer.  Uses only Python's standard library, so
                      nothing extra has to be installed.
    AskWorker         Runs the request in a background thread so the
                      program does not freeze while waiting.
    AskSettingsDialog The window where the key, the model and the
                      Summarize instruction are entered.

Author: Andrew Hopkins
"""

import html
import json
import os
import re
import socket
import sqlite3
import sys
import urllib.error
import urllib.request

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout,
                             QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                             QVBoxLayout)


# ---------------------------------------------------------------------------
# Settings shared by the classes below
# ---------------------------------------------------------------------------

# The models offered in the settings window:
#   label shown to the user -> (model id, $ per million input tokens,
#                               $ per million output tokens)
# Prices are Anthropic's list prices at the time of writing (Nov 2026)
# and are only used to show an estimate; the real charge is whatever
# Anthropic bills.  Haiku is the low-cost choice and is the default.
MODELS = {
    "Claude Haiku 5.5 (lowest cost)": ("claude-haiku-5-5", 0.10, 0.50),
    "Claude Sonnet 5.5 (deeper answers, about 20 times the cost)": ("claude-sonnet-5-5", 2.00, 10.00),
}
DEFAULT_MODEL_LABEL = "Claude Haiku 5.5 (lowest cost)"

# What the Summarize button asks, until the user changes it in Settings
DEFAULT_INSTRUCTION = (
    "Summarize how the search words are used in these verses. Group the "
    "verses by sense or theme and give the references for each group. "
    "Where the translations differ in a way that changes the meaning, "
    "point that out."
)

# Standing guidance sent with every question.  It keeps the answers tied
# to the verses that were actually sent.
SYSTEM_PROMPT = (
    "You are helping a Bible student study verses found with a Bible "
    "search program. The first message gives the verses and then a "
    "question; later messages are follow-up questions about the same "
    "verses. Answer the question that is asked, directly and in plain "
    "language.\n"
    "- If FOCUS VERSES are named, the questions are about those verses. "
    "Read them in the light of the other verses and the chapter given as "
    "context, and say how the context bears on them.\n"
    "- Cite verses by reference (for example Ezk 7:15). Quote only from "
    "the text you were given.\n"
    "- Indented lines under a verse show how other English translations "
    "word a King James phrase; the codes in brackets are translation "
    "abbreviations. Use them when they shed light on the question, and "
    "pass over differences that are only style.\n"
    "- You may draw on what you know of the Hebrew or Greek, the "
    "history, and the rest of Scripture, but say plainly when you are "
    "going beyond the text on the page, and be modest about anything you "
    "are not sure of. You were given English translations only.\n"
    "- Where Christian traditions read a passage differently, describe "
    "the main readings fairly without choosing one.\n"
    "- Keep answers to what the question needs, usually under 400 words. "
    "Use short headings or lists only when they help."
)

# Largest block of verses sent, in characters.  About 3 characters make
# one token, so this stays inside the lower price band of Claude Haiku
# (100,000 tokens) with room left for a long conversation.
MAX_CONTEXT_CHARS = 240_000

# Whole chapters are only added when the verses come from this many
# chapters or fewer.  A word search that lands all over the Bible would
# otherwise pull in dozens of chapters.
MAX_CONTEXT_CHAPTERS = 4

# Most output the model may produce for one answer, thinking included
MAX_OUTPUT_TOKENS = 8000

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"


# ---------------------------------------------------------------------------
# ApiKeyStore
# ---------------------------------------------------------------------------

class ApiKeyStore:
    """
    Keeps the Anthropic API key in a file in the user's home folder.

    The key is deliberately NOT kept in bible_search_lite_config.json.
    That file sits in the project folder, and the project is public on
    GitHub, so a single accidental commit would publish the key.

    Where the file lives:
        Linux    ~/.config/bible-search-lite/claude_api_key
        Windows  %APPDATA%\\BibleSearchLite\\claude_api_key

    If no key file exists, the environment variable ANTHROPIC_API_KEY is
    used when it is set.
    """

    def __init__(self):
        if sys.platform.startswith("win"):
            base = os.environ.get("APPDATA") or os.path.expanduser("~")
            folder = os.path.join(base, "BibleSearchLite")
        else:
            base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(
                os.path.expanduser("~"), ".config")
            folder = os.path.join(base, "bible-search-lite")
        self.path = os.path.join(folder, "claude_api_key")

    def load(self):
        """
        Returns:
            str: The stored key, or "" when there is none.
        """
        try:
            with open(self.path, "r", encoding="utf-8") as handle:
                key = handle.read().strip()
            if key:
                return key
        except OSError:
            pass
        return os.environ.get("ANTHROPIC_API_KEY", "").strip()

    def save(self, key):
        """
        Store the key (or remove the file when the key is empty).

        Args:
            key (str): The API key as typed by the user.
        """
        key = (key or "").strip()
        if not key:
            # An empty box means "forget my key"
            if os.path.exists(self.path):
                os.remove(self.path)
            return
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(key + "\n")
        # On Linux make the file readable by this user only
        if not sys.platform.startswith("win"):
            os.chmod(self.path, 0o600)


# ---------------------------------------------------------------------------
# ChapterSource
# ---------------------------------------------------------------------------

class ChapterSource:
    """
    Reads whole chapters from the Bible Search Lite database, so the AI
    can read the focus verses in the light of their chapter even when
    only a verse or two was searched for.  The database is only read.
    """

    def __init__(self, database_path):
        """
        Args:
            database_path (str): Path to bibles.db.
        """
        self.database_path = database_path

    def chapter(self, translation, book_abbrev, chapter):
        """
        Read one chapter in one translation.

        Args:
            translation (str): Translation abbreviation, e.g. "KJV".
            book_abbrev (str): Book abbreviation, e.g. "Ezk".
            chapter (int): Chapter number.

        Returns:
            list: (verse_number, text) pairs in order; empty when the
            translation does not have that chapter.
        """
        conn = sqlite3.connect(f"file:{self.database_path}?mode=ro", uri=True)
        try:
            return conn.execute(
                """
                SELECT v.verse_number, vt.text
                  FROM verses v
                  JOIN books b        ON b.id = v.book_id
                  JOIN verse_texts vt ON vt.verse_id = v.id
                  JOIN translations t ON t.id = vt.translation_id
                 WHERE b.abbreviation = ? AND v.chapter = ? AND t.abbreviation = ?
                 ORDER BY v.verse_number
                """, (book_abbrev, chapter, translation)).fetchall()
        finally:
            conn.close()


# ---------------------------------------------------------------------------
# ContextBuilder
# ---------------------------------------------------------------------------

class ContextBuilder:
    """
    Builds the block of verses that is sent with the first question of a
    conversation, from the verses showing in the Search Results window.
    """

    @staticmethod
    def html_to_text(markup):
        """
        Turn the comparison HTML shown under a verse into plain text.

        "<b>without form</b> &rarr; formless (WEB)<br>..." becomes
        "without form -> formless (WEB)" with one difference per line.
        """
        if not markup:
            return ""
        text = re.sub(r"<br\s*/?>", "\n", markup)
        text = re.sub(r"<[^>]+>", "", text)
        text = html.unescape(text).replace("→", "->").replace("•", "|")
        text = text.replace(" ", " ")
        lines = [re.sub(r"\s+", " ", line).strip() for line in text.split("\n")]
        return "\n".join(line for line in lines if line)

    def build(self, search_term, verses, compare_mode=False, chapters=None):
        """
        Build the block of verses.

        Args:
            search_term (str): What the user searched for.
            verses (list): One dict per verse on screen, in order, with
                'reference' (e.g. "KJV Ezk 7:15"), 'text', and after a
                Compare search 'detail' and 'summary' (the translation
                differences as plain text).
            compare_mode (bool): True when the results came from a
                Compare search.
            chapters (list, optional): Whole chapters to add as context,
                each a dict with 'title' (e.g. "Ezk 7 (KJV)") and
                'verses' (list of (number, text)).

        Returns:
            tuple: (context_text, verses_sent, level) where level is
            "full", "summary" or "verses", telling how much of the
            translation differences could be included.
        """
        # Try the fullest form first and step down until it fits:
        #   full     verse + every translation difference
        #   summary  verse + the one-line summary of differences
        #   verses   verse text only
        levels = ["full", "summary", "verses"] if compare_mode else ["verses"]
        body, sent, level = "", 0, levels[-1]
        for level in levels:
            body, sent = self._verse_block(verses, level)
            if sent == len(verses):
                break     # everything fitted at this level

        heading = [f'Search made in the program: "{search_term}"',
                   f"Verses found and shown: {len(verses)}"]
        if sent < len(verses):
            heading.append(f"Only the first {sent} verses are included below "
                           f"because the list is very long.")
        if compare_mode and level != "verses":
            heading.append("Each verse is the King James Version. The indented "
                           "lines under a verse give other translations' wording "
                           "for the KJV phrase before the arrow or colon.")

        parts = ["\n".join(heading), "VERSES FOUND:\n" + body]

        # Whole chapters, written compactly: the verse number then the text
        for chapter in chapters or []:
            lines = [f"{number} {text}" for number, text in chapter['verses']]
            parts.append(f"CHAPTER CONTEXT, {chapter['title']}:\n" + "\n".join(lines))

        return "\n\n".join(parts), sent, level

    def _verse_block(self, verses, level):
        """
        Lay the verses out as text at one level of detail, stopping when
        the size limit is reached.

        Returns:
            tuple: (text, number of verses included)
        """
        parts, size, sent = [], 0, 0
        for verse in verses:
            entry = f"{verse['reference']}  {verse['text']}"
            extra = ""
            if level == "full":
                extra = verse.get("detail") or verse.get("summary") or ""
            elif level == "summary":
                extra = verse.get("summary") or ""
            if extra:
                entry += "\n" + "\n".join("    " + line for line in extra.split("\n"))
            if size + len(entry) > MAX_CONTEXT_CHARS:
                break
            parts.append(entry)
            size += len(entry) + 1
            sent += 1
        return "\n".join(parts), sent


# ---------------------------------------------------------------------------
# Conversation
# ---------------------------------------------------------------------------

class Conversation:
    """
    One back-and-forth with the AI about one set of verses.

    The verses (the "context") are sent once, in front of the first
    question.  Every later question is sent together with all the
    earlier questions and answers, which is how the AI "remembers" the
    conversation: it is given the whole of it each time.
    """

    def __init__(self, context_text, signature):
        """
        Args:
            context_text (str): The block of verses from ContextBuilder.
            signature: Anything that identifies the set of verses this
                conversation is about.  When the verses on screen no
                longer match it, a new conversation is started.
        """
        self.context_text = context_text
        self.signature = signature
        self.turns = []            # (question as sent, answer) pairs
        self.last_focus = None     # focus verses named in the latest question

    def messages_for(self, question, focus_refs):
        """
        Build the full list of messages to send for a new question.

        Args:
            question (str): The question just typed.
            focus_refs (list): References of the checked verses, e.g.
                ["Ezk 7:15", "Ezk 7:16"]; empty when none are checked.

        Returns:
            tuple: (messages, question_as_sent).  messages is the list
            the API expects; question_as_sent is the question with any
            note about the focus verses in front of it.
        """
        # Name the focus verses with the first question, and again
        # whenever the checked boxes have changed since the last question.
        question_as_sent = question
        if focus_refs != self.last_focus:
            if focus_refs:
                question_as_sent = ("FOCUS VERSES: " + ", ".join(focus_refs)
                                    + "\n\n" + question)
            elif self.last_focus:
                question_as_sent = ("(No particular focus verses now; consider "
                                    "all the verses.)\n\n" + question)

        messages = []
        for index, (earlier_question, answer) in enumerate(self.turns):
            content = earlier_question
            if index == 0:
                content = self.context_text + "\n\nQUESTION:\n" + earlier_question
            messages.append({"role": "user", "content": content})
            messages.append({"role": "assistant", "content": answer})

        content = question_as_sent
        if not self.turns:
            content = self.context_text + "\n\nQUESTION:\n" + question_as_sent
        messages.append({"role": "user", "content": content})
        return messages, question_as_sent

    def record(self, question_as_sent, answer, focus_refs):
        """Remember a question and its answer once the answer has arrived."""
        self.turns.append((question_as_sent, answer))
        self.last_focus = list(focus_refs)

    def size_in_chars(self):
        """Rough size of everything a new question would send."""
        return len(self.context_text) + sum(len(q) + len(a) for q, a in self.turns)


# ---------------------------------------------------------------------------
# ClaudeClient
# ---------------------------------------------------------------------------

class AskError(Exception):
    """A problem with a question, with a message fit to show the user."""


class ClaudeClient:
    """
    Sends one request to Anthropic's Messages API and returns the answer.
    Only Python's standard library is used.
    """

    def __init__(self, api_key, model_id, timeout=180):
        """
        Args:
            api_key (str): The user's Anthropic API key.
            model_id (str): For example "claude-haiku-5-5".
            timeout (int): Seconds to wait for the answer.
        """
        self.api_key = api_key
        self.model_id = model_id
        self.timeout = timeout

    def ask(self, messages, system_prompt=SYSTEM_PROMPT):
        """
        Send the conversation so far and wait for the next answer.

        Args:
            messages (list): From Conversation.messages_for().
            system_prompt (str): Standing guidance for the model.

        Returns:
            tuple: (answer_text, usage) where usage is a dict holding
            'input_tokens' and 'output_tokens'.

        Raises:
            AskError: With a plain-language reason.
        """
        payload = {
            "model": self.model_id,
            "max_tokens": MAX_OUTPUT_TOKENS,
            "system": system_prompt,
            "messages": messages,
        }
        request = urllib.request.Request(
            API_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": API_VERSION,
                "content-type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                reply = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            raise AskError(self._explain_http_error(error)) from error
        except (urllib.error.URLError, socket.timeout, TimeoutError) as error:
            raise AskError(
                "Could not reach the Claude service. Check the internet "
                f"connection and try again. ({error})") from error
        except (ValueError, OSError) as error:
            raise AskError(f"The reply could not be read: {error}") from error

        # The reply is a list of blocks. Blocks of type "text" hold the
        # answer; "thinking" blocks hold the model's working and are skipped.
        answer = "\n".join(block.get("text", "")
                           for block in reply.get("content", [])
                           if block.get("type") == "text").strip()
        if not answer:
            reason = reply.get("stop_reason", "unknown")
            raise AskError(f"Claude returned no text (stop reason: {reason}).")
        return answer, reply.get("usage", {})

    @staticmethod
    def _explain_http_error(error):
        """Turn an HTTP error from the service into a plain message."""
        detail = ""
        try:
            body = json.loads(error.read().decode("utf-8"))
            detail = body.get("error", {}).get("message", "")
        except Exception:
            pass
        if error.code == 401:
            return ("The API key was not accepted. Check the key under "
                    "Settings, Ask AI Settings.")
        if error.code == 403:
            return f"The API key is not allowed to do this. {detail}"
        if error.code == 404:
            return f"The chosen model was not found. Pick another model in Settings. {detail}"
        if error.code == 429:
            return f"The Claude service says the account's limit was reached. Wait a little and try again. {detail}"
        if error.code == 400:
            return f"The request was refused: {detail}"
        if error.code in (500, 529):
            return "The Claude service is busy or having trouble. Try again in a minute."
        return f"The Claude service returned error {error.code}. {detail}"


def estimate_tokens(char_count):
    """Rough count of tokens for a number of characters (about 3 per token)."""
    return int(char_count / 3) + 1


def cost_in_dollars(model_label, input_tokens, output_tokens):
    """
    Work out the list-price cost of one question.

    Args:
        model_label (str): A key of MODELS.
        input_tokens, output_tokens (int): Token counts.

    Returns:
        float: Cost in US dollars.
    """
    model_id, price_in, price_out = MODELS.get(model_label, MODELS[DEFAULT_MODEL_LABEL])
    # Claude Haiku costs five times as much for requests over 100,000 tokens
    if "haiku" in model_id and input_tokens > 100_000:
        price_in, price_out = price_in * 5, price_out * 5
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


def format_cost(dollars):
    """Show a small dollar amount readably: "$0.004" or "less than $0.001"."""
    if dollars < 0.001:
        return "less than $0.001"
    if dollars < 0.10:
        return f"about ${dollars:.3f}"
    return f"about ${dollars:.2f}"


# ---------------------------------------------------------------------------
# AskWorker
# ---------------------------------------------------------------------------

class AskWorker(QThread):
    """
    Sends one question in a background thread.

    Signals:
        succeeded(str, dict): The answer text and the usage figures.
        failed(str): A plain-language reason the question failed.
    """

    succeeded = pyqtSignal(str, dict)
    failed = pyqtSignal(str)

    def __init__(self, client, messages, parent=None):
        """
        Args:
            client (ClaudeClient): Ready-made client for the chosen model.
            messages (list): The conversation to send.
        """
        super().__init__(parent)
        self.client = client
        self.messages = messages

    def run(self):
        """Called by Qt in the background thread."""
        try:
            answer, usage = self.client.ask(self.messages)
            self.succeeded.emit(answer, usage)
        except AskError as error:
            self.failed.emit(str(error))
        except Exception as error:          # anything unexpected
            self.failed.emit(f"Unexpected problem: {error}")


# ---------------------------------------------------------------------------
# AskSettingsDialog
# ---------------------------------------------------------------------------

class AskSettingsDialog(QDialog):
    """
    The window for the Ask AI settings: API key, model and the
    instruction the Summarize button sends.

    After exec() returns True, read the results from:
        dialog.api_key(), dialog.model_label(), dialog.instruction()
    """

    def __init__(self, parent, api_key, model_label, instruction, key_path):
        """
        Args:
            parent: The main window.
            api_key (str): The key stored now ("" when none).
            model_label (str): The model chosen now (a key of MODELS).
            instruction (str): The Summarize instruction used now.
            key_path (str): Where the key file is kept, shown to the user.
        """
        super().__init__(parent)
        self.setWindowTitle("Ask AI Settings")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)

        intro = QLabel(
            "The <b>Ask</b> button lets you put questions to Claude, an AI model "
            "from Anthropic, about the verses showing in the Search Results window. "
            "The answers appear on the Ask AI page of Window 1.<br>"
            "It needs an API key from the Claude Platform website "
            "(platform.claude.com). Each question is charged to that account; "
            "with the lowest cost model a question about a whole chapter costs "
            "a small fraction of a cent.")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        # --- API key (hidden like a password unless "Show" is ticked) ---
        layout.addWidget(QLabel("<b>API key</b>"))
        key_row = QHBoxLayout()
        self.key_edit = QLineEdit(api_key)
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_edit.setPlaceholderText("Paste your Anthropic API key here")
        key_row.addWidget(self.key_edit)
        show_box = QCheckBox("Show")
        show_box.stateChanged.connect(
            lambda state: self.key_edit.setEchoMode(
                QLineEdit.EchoMode.Normal if state == 2 else QLineEdit.EchoMode.Password))
        key_row.addWidget(show_box)
        layout.addLayout(key_row)
        where = QLabel(f"The key is kept on this computer only, in:<br>{html.escape(key_path)}<br>"
                       "It is not stored in the program folder. Clear the box to remove it.")
        where.setWordWrap(True)
        where.setStyleSheet("color: #666; font-size: 10px;")
        layout.addWidget(where)

        # --- Model ---
        layout.addWidget(QLabel("<b>Model</b>"))
        self.model_combo = QComboBox()
        self.model_combo.addItems(list(MODELS))
        if model_label in MODELS:
            self.model_combo.setCurrentText(model_label)
        layout.addWidget(self.model_combo)

        # --- Instruction for the Summarize button ---
        layout.addWidget(QLabel("<b>What the Summarize button asks</b>"))
        self.instruction_edit = QPlainTextEdit(instruction)
        self.instruction_edit.setMinimumHeight(90)
        layout.addWidget(self.instruction_edit)
        reset_btn = QPushButton("Put back the standard instruction")
        reset_btn.clicked.connect(
            lambda: self.instruction_edit.setPlainText(DEFAULT_INSTRUCTION))
        layout.addWidget(reset_btn)

        caution = QLabel("An AI answer is a study aid. It can be mistaken, "
                         "so check what it says against the verses.")
        caution.setWordWrap(True)
        caution.setStyleSheet("color: #666;")
        layout.addWidget(caution)

        # --- Save / Cancel ---
        buttons = QHBoxLayout()
        buttons.addStretch()
        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(save_btn)
        buttons.addWidget(cancel_btn)
        layout.addLayout(buttons)

    def api_key(self):
        """The key as typed (spaces at the ends removed)."""
        return self.key_edit.text().strip()

    def model_label(self):
        """The chosen model (a key of MODELS)."""
        return self.model_combo.currentText()

    def instruction(self):
        """The instruction text, or the standard one if the box is empty."""
        return self.instruction_edit.toPlainText().strip() or DEFAULT_INSTRUCTION

"""
MANUAL - Cognitive Fitness Application

A high-friction mental workout application that combats AI-induced cognitive atrophy.
Uses an industrial, terminal-style aesthetic with a pilot/autopilot metaphor.
"""

import streamlit as st
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
import random
import plotly.graph_objects as go
import numpy as np


# ============================================================================
# DATA PERSISTENCE LAYER
# ============================================================================

class DataStore:
    """Handles JSON file operations for user data persistence"""
    
    def __init__(self, file_path: str = "user_data.json"):
        """
        Initialize data store with file path
        
        Args:
            file_path: Path to JSON file for data storage
        """
        self.file_path = Path(file_path)
    
    def load_user_data(self) -> Dict:
        """
        Loads user data from JSON file.
        Handles missing files and corrupted JSON gracefully.
        
        Returns:
            dict containing streak and workout_history
        """
        # Initialize default structure
        default_data = {
            "streak": 0,
            "last_workout_date": None,
            "workout_history": []
        }
        
        # Check if file exists
        if not self.file_path.exists():
            return default_data
        
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            # Validate structure
            if not isinstance(data, dict):
                return default_data
            
            # Ensure required keys exist
            if "streak" not in data:
                data["streak"] = 0
            if "last_workout_date" not in data:
                data["last_workout_date"] = None
            if "workout_history" not in data:
                data["workout_history"] = []
                
            return data
            
        except (json.JSONDecodeError, IOError) as e:
            # Handle corrupted JSON by backing up and returning default
            if self.file_path.exists():
                backup_path = self.file_path.with_suffix('.json.backup')
                try:
                    self.file_path.rename(backup_path)
                except Exception:
                    pass
            return default_data
    
    def save_workout(self, workout_record: Dict) -> None:
        """
        Saves completed workout to history.
        
        Args:
            workout_record: Dict with timestamp, response, ai_urge, confidence, day_type
        """
        # Load existing data
        data = self.load_user_data()
        
        # Add workout to history
        data["workout_history"].append(workout_record)
        
        # Update last workout date
        data["last_workout_date"] = workout_record.get("date")
        
        # Write to file
        self._write_data(data)
    
    def update_streak(self, new_streak: int) -> None:
        """
        Updates streak count in storage
        
        Args:
            new_streak: New streak value
        """
        data = self.load_user_data()
        data["streak"] = new_streak
        self._write_data(data)
    
    def get_workout_history(self) -> List[Dict]:
        """
        Returns list of all workout records
        
        Returns:
            List of workout record dictionaries
        """
        data = self.load_user_data()
        return data.get("workout_history", [])
    
    def _write_data(self, data: Dict) -> None:
        """
        Internal method to write data to JSON file
        
        Args:
            data: Dictionary to write to file
        """
        try:
            with open(self.file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except IOError as e:
            # If write fails, try temp directory
            temp_path = Path.home() / '.manual_backup.json'
            try:
                with open(temp_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
            except Exception:
                pass


# ============================================================================
# BUSINESS LOGIC LAYER
# ============================================================================

class StreakCalculator:
    """Calculates and validates streak counts"""
    
    @staticmethod
    def calculate_current_streak(workout_history: List[Dict]) -> int:
        """
        Calculates current streak from workout history.
        Counts consecutive days with at least one workout.
        
        Args:
            workout_history: List of workout records with timestamps
            
        Returns:
            Current consecutive day count
        """
        if not workout_history:
            return 0
        
        # Sort by date (most recent first)
        sorted_history = sorted(
            workout_history,
            key=lambda x: x.get("date", ""),
            reverse=True
        )
        
        # Get today's date
        today = datetime.now().date()
        
        # Track unique workout dates
        workout_dates = set()
        for record in sorted_history:
            date_str = record.get("date")
            if date_str:
                try:
                    workout_date = datetime.fromisoformat(date_str).date()
                    workout_dates.add(workout_date)
                except (ValueError, TypeError):
                    continue
        
        if not workout_dates:
            return 0
        
        # Sort dates in descending order
        sorted_dates = sorted(workout_dates, reverse=True)
        most_recent = sorted_dates[0]
        
        # Check if streak is broken (more than 1 day gap from today)
        if StreakCalculator.should_reset_streak(most_recent, today):
            return 0
        
        # Count consecutive days
        streak = 0
        expected_date = today
        
        for workout_date in sorted_dates:
            # Check if this date is the expected date or yesterday
            if workout_date == expected_date or workout_date == expected_date - timedelta(days=1):
                streak += 1
                expected_date = workout_date - timedelta(days=1)
            else:
                # Gap found, stop counting
                break
        
        return streak
    
    @staticmethod
    def should_reset_streak(last_workout_date, current_date) -> bool:
        """
        Determines if streak should be reset.
        Streak resets if more than 1 day has passed without a workout.
        
        Args:
            last_workout_date: Date of last completed workout (date object or string)
            current_date: Current date (date object or string)
            
        Returns:
            True if more than 1 day has passed
        """
        # Handle None case
        if last_workout_date is None:
            return True
        
        # Convert strings to date objects if needed
        if isinstance(last_workout_date, str):
            try:
                last_workout_date = datetime.fromisoformat(last_workout_date).date()
            except (ValueError, TypeError):
                return True
        
        if isinstance(current_date, str):
            try:
                current_date = datetime.fromisoformat(current_date).date()
            except (ValueError, TypeError):
                return True
        
        # Calculate day difference
        day_diff = (current_date - last_workout_date).days
        
        # Reset if more than 1 day has passed
        return day_diff > 1


class PromptLibrary:
    """Manages and serves cognitive prompts with mission parameters"""
    
    def __init__(self):
        """Initialize prompt library with prompts and cognitive targets"""
        self.prompts = [
            {
                "prompt": "Describe the smell of rain without using the word 'wet'",
                "target": "Sensory Recall / Olfactory Mapping"
            },
            {
                "prompt": "Explain the concept of silence to someone who has never heard",
                "target": "Theory of Mind / Perspective Shifting"
            },
            {
                "prompt": "What does the color blue taste like?",
                "target": "Cross-Modal Synthesis / Synesthetic Thinking"
            },
            {
                "prompt": "Describe the feeling of nostalgia without naming any memories",
                "target": "Abstract Emotional Processing"
            },
            {
                "prompt": "How would you explain the passage of time to an immortal being?",
                "target": "Temporal Reasoning / Conceptual Inversion"
            },
            {
                "prompt": "If you could only communicate through textures, how would you express anger?",
                "target": "Tactile Abstraction / Emotional Translation"
            },
            {
                "prompt": "Describe a circle to someone who has only experienced straight lines",
                "target": "Spatial Reasoning / Geometric Conceptualization"
            },
            {
                "prompt": "What would gravity feel like if it pushed instead of pulled?",
                "target": "Physical Intuition Inversion / Counterfactual Thinking"
            },
            {
                "prompt": "Explain why a mirror reverses left and right but not up and down",
                "target": "Spatial Logic / Perceptual Analysis"
            },
            {
                "prompt": "If thoughts had weight, what would yours feel like right now?",
                "target": "Metacognitive Awareness / Metaphorical Reasoning"
            },
            {
                "prompt": "Describe the difference between 'lonely' and 'alone' without using emotions",
                "target": "Semantic Differentiation / Conceptual Precision"
            },
            {
                "prompt": "How would you teach the concept of 'zero' to ancient humans?",
                "target": "Abstract Mathematical Thinking / Historical Perspective"
            },
            {
                "prompt": "What does the inside of a black hole look like from the perspective of light?",
                "target": "Relativistic Thinking / Perspective Shifting"
            },
            {
                "prompt": "Describe the taste of your favorite song",
                "target": "Synesthetic Translation / Cross-Sensory Mapping"
            },
            {
                "prompt": "If colors had personalities, what kind of person would orange be?",
                "target": "Anthropomorphic Reasoning / Associative Thinking"
            },
            {
                "prompt": "Explain why nothing can be truly random without using probability",
                "target": "Deterministic Logic / Philosophical Reasoning"
            },
            {
                "prompt": "Describe what it feels like when a word is on the tip of your tongue",
                "target": "Metacognitive Description / Memory Process Awareness"
            },
            {
                "prompt": "How would you explain the concept of 'home' to a nomadic AI?",
                "target": "Cultural Abstraction / Emotional Geography"
            },
            {
                "prompt": "What would happen if everyone forgot the same word simultaneously?",
                "target": "Linguistic Thought Experiment / Social Dynamics"
            },
            {
                "prompt": "Describe the moment between sleeping and waking without using time words",
                "target": "Liminal State Description / Temporal Abstraction"
            },
            {
                "prompt": "If you could only save one sense, which would preserve the most of who you are?",
                "target": "Identity Philosophy / Sensory Hierarchy"
            },
            {
                "prompt": "Explain why a joke is funny without retelling it or using the word 'funny'",
                "target": "Humor Deconstruction / Meta-Analysis"
            },
            {
                "prompt": "Describe the shape of a decision you made today",
                "target": "Abstract Visualization / Decision Architecture"
            },
            {
                "prompt": "What would music sound like if time moved backwards?",
                "target": "Temporal Inversion / Auditory Imagination"
            },
            {
                "prompt": "How would you prove you're not dreaming right now?",
                "target": "Epistemological Reasoning / Reality Testing"
            },
            {
                "prompt": "Describe the color of Tuesday",
                "target": "Synesthetic Association / Temporal-Visual Mapping"
            },
            {
                "prompt": "If memories were physical objects, what material would yours be made of?",
                "target": "Memory Materialization / Metaphorical Thinking"
            },
            {
                "prompt": "Explain the difference between 'looking' and 'seeing' using only physical descriptions",
                "target": "Perceptual Distinction / Phenomenological Analysis"
            },
            {
                "prompt": "What does the number 7 feel like in your hands?",
                "target": "Abstract-to-Concrete Translation / Numerical Embodiment"
            },
            {
                "prompt": "Describe the texture of a lie",
                "target": "Moral Synesthesia / Ethical Materialization"
            }
        ]
    
    def get_random_prompt(self) -> Dict:
        """
        Returns a randomly selected prompt with its cognitive target
        
        Returns:
            Dict with 'prompt' and 'target' keys
        """
        if not self.prompts:
            return {
                "prompt": "Describe your current thoughts without using the letter 'e'",
                "target": "Linguistic Constraint Processing"
            }
        return random.choice(self.prompts)
    
    def get_all_prompts(self) -> List[Dict]:
        """
        Returns all available prompts with targets
        
        Returns:
            List of prompt dictionaries
        """
        return self.prompts.copy()


class RankCalculator:
    """Calculates pilot rank based on total Manual days"""
    
    RANKS = [
        {"name": "PASSENGER", "min_days": 0, "max_days": 5, "color": "#666666"},
        {"name": "OBSERVER", "min_days": 6, "max_days": 20, "color": "#888888"},
        {"name": "OPERATOR", "min_days": 21, "max_days": 50, "color": "#4ade80"},
        {"name": "PILOT", "min_days": 51, "max_days": 100, "color": "#00d9ff"},
        {"name": "COMMANDER", "min_days": 101, "max_days": float('inf'), "color": "#ffd700"}
    ]
    
    @staticmethod
    def calculate_rank(workout_history: List[Dict]) -> Dict:
        """
        Calculates current rank based on total Manual days
        
        Args:
            workout_history: List of workout records
            
        Returns:
            Dict with rank name, total manual days, color, and progress to next rank
        """
        # Count total Manual days
        manual_days = sum(1 for record in workout_history if record.get("day_type") == "manual")
        
        # Find current rank
        current_rank = None
        for rank in RankCalculator.RANKS:
            if rank["min_days"] <= manual_days <= rank["max_days"]:
                current_rank = rank
                break
        
        if not current_rank:
            current_rank = RankCalculator.RANKS[-1]  # Default to highest rank
        
        # Calculate progress to next rank
        next_rank_index = RankCalculator.RANKS.index(current_rank) + 1
        if next_rank_index < len(RankCalculator.RANKS):
            next_rank = RankCalculator.RANKS[next_rank_index]
            days_to_next = next_rank["min_days"] - manual_days
            progress_percent = int((manual_days - current_rank["min_days"]) / 
                                 (next_rank["min_days"] - current_rank["min_days"]) * 100)
        else:
            days_to_next = 0
            progress_percent = 100
            next_rank = None
        
        return {
            "name": current_rank["name"],
            "color": current_rank["color"],
            "manual_days": manual_days,
            "days_to_next": days_to_next,
            "progress_percent": progress_percent,
            "next_rank": next_rank["name"] if next_rank else None
        }


class DayTypeClassifier:
    """Determines if a workout qualifies as Manual or Passenger day"""
    
    @staticmethod
    def classify_day(ai_urge: bool, confidence: int) -> str:
        """
        Classifies workout day type based on AI urge and confidence.
        
        Classification Logic:
        - Manual Day: ai_urge == False AND confidence >= 70
        - Passenger Day: ai_urge == True OR confidence < 70
        
        Args:
            ai_urge: Whether user felt urge to use AI
            confidence: Confidence percentage (0-100)
            
        Returns:
            "manual" or "passenger"
        """
        if not ai_urge and confidence >= 70:
            return "manual"
        return "passenger"


# ============================================================================
# VISUALIZATION FUNCTIONS
# ============================================================================

def create_brain_visualization(manual_days: List[int], passenger_days: List[int], dates: List[str]) -> go.Figure:
    """
    Creates a brain constellation visualization (like zodiac signs).
    Brain outline with blue/red dots inside representing Manual/Passenger days.
    
    Args:
        manual_days: List of manual day counts per date
        passenger_days: List of passenger day counts per date
        dates: List of date strings
        
    Returns:
        Plotly Figure object with 3D visualization
    """
    # Create brain outline (constellation style)
    # Brain outline points (side view of brain)
    outline_points = [
        # Top of brain
        (0, 2.5), (0.5, 2.6), (1, 2.5), (1.5, 2.3), (2, 2),
        # Front of brain
        (2.3, 1.5), (2.5, 1), (2.6, 0.5), (2.5, 0), (2.3, -0.5),
        # Bottom front
        (2, -1), (1.5, -1.3), (1, -1.4), (0.5, -1.3), (0, -1.2),
        # Bottom back
        (-0.5, -1.1), (-1, -1), (-1.5, -0.8), (-1.8, -0.5),
        # Back of brain
        (-2, 0), (-2.1, 0.5), (-2, 1), (-1.8, 1.5), (-1.5, 2),
        # Back top
        (-1, 2.3), (-0.5, 2.5), (0, 2.5)
    ]
    
    # Create 3D brain outline
    x_outline = [p[0] for p in outline_points]
    y_outline = [0 for _ in outline_points]  # Flat in Y
    z_outline = [p[1] for p in outline_points]
    
    # Add some depth variation
    y_outline_front = [0.3 for _ in outline_points]
    y_outline_back = [-0.3 for _ in outline_points]
    
    # Position dots inside brain shape
    x_dots = []
    y_dots = []
    z_dots = []
    colors = []
    sizes = []
    hover_texts = []
    
    for i, (manual, passenger, date) in enumerate(zip(manual_days, passenger_days, dates)):
        # Random position inside brain bounds
        x = np.random.uniform(-1.8, 2.3)
        y = np.random.uniform(-0.2, 0.2)
        z = np.random.uniform(-1.2, 2.3)
        
        # Check if point is roughly inside brain shape (simplified)
        if -2 < x < 2.5 and -1.5 < z < 2.5:
            x_dots.append(x)
            y_dots.append(y)
            z_dots.append(z)
            
            # Color based on day type
            if manual == 1:
                colors.append('#4ade80')  # Blue/Green for Manual
                sizes.append(18)
                hover_texts.append(f"{date}<br>MANUAL DAY<br>Cognitive Independence ✓")
            else:
                colors.append('#f87171')  # Red for Passenger
                sizes.append(15)
                hover_texts.append(f"{date}<br>PASSENGER DAY<br>AI Dependent")
    
    # Create figure
    fig = go.Figure()
    
    # Add brain outline (front layer)
    fig.add_trace(go.Scatter3d(
        x=x_outline,
        y=y_outline_front,
        z=z_outline,
        mode='lines',
        line=dict(color='#666666', width=4),
        hoverinfo='skip',
        showlegend=False,
        name='Brain Outline'
    ))
    
    # Add brain outline (back layer)
    fig.add_trace(go.Scatter3d(
        x=x_outline,
        y=y_outline_back,
        z=z_outline,
        mode='lines',
        line=dict(color='#444444', width=3),
        hoverinfo='skip',
        showlegend=False,
        name='Brain Outline Back'
    ))
    
    # Add dots (days) inside brain
    fig.add_trace(go.Scatter3d(
        x=x_dots,
        y=y_dots,
        z=z_dots,
        mode='markers',
        marker=dict(
            size=sizes,
            color=colors,
            line=dict(color='#ffffff', width=1),
            opacity=0.95
        ),
        text=hover_texts,
        hoverinfo='text',
        showlegend=False
    ))
    
    # Update layout for dark theme
    fig.update_layout(
        scene=dict(
            xaxis=dict(visible=False),
            yaxis=dict(visible=False),
            zaxis=dict(visible=False),
            bgcolor='#0a0a0a',
            camera=dict(
                eye=dict(x=1.8, y=1.8, z=1.2)
            ),
            aspectmode='data'
        ),
        paper_bgcolor='#0a0a0a',
        plot_bgcolor='#0a0a0a',
        height=500,
        margin=dict(l=0, r=0, t=0, b=0),
        showlegend=False
    )
    
    return fig


# ============================================================================
# STATE MANAGEMENT LAYER
# ============================================================================

class SessionStateManager:
    """Manages Streamlit session state and screen flow"""
    
    @staticmethod
    def initialize_session() -> None:
        """Initialize session state variables if they don't exist"""
        if "current_screen" not in st.session_state:
            st.session_state.current_screen = "airlock"
        
        if "workout_data" not in st.session_state:
            st.session_state.workout_data = {
                "prompt": None,
                "target": None,
                "start_time": None,
                "response_text": ""
            }
        
        if "audit_data" not in st.session_state:
            st.session_state.audit_data = {
                "ai_urge": None,
                "confidence": 50
            }
        
        if "timer_start" not in st.session_state:
            st.session_state.timer_start = None
        
        if "response_text" not in st.session_state:
            st.session_state.response_text = ""
    
    @staticmethod
    def get_current_screen() -> str:
        """
        Returns current screen identifier
        
        Returns:
            Screen name: "airlock", "workout", "mirror", or "data"
        """
        return st.session_state.get("current_screen", "airlock")
    
    @staticmethod
    def advance_to_screen(screen_name: str) -> None:
        """
        Transitions to specified screen
        
        Args:
            screen_name: Target screen ("airlock", "workout", "mirror", "data")
        """
        valid_screens = ["airlock", "workout", "mirror", "data"]
        if screen_name in valid_screens:
            st.session_state.current_screen = screen_name
    
    @staticmethod
    def reset_session() -> None:
        """Resets session for new workout"""
        st.session_state.current_screen = "airlock"
        st.session_state.workout_data = {
            "prompt": None,
            "target": None,
            "start_time": None,
            "response_text": ""
        }
        st.session_state.audit_data = {
            "ai_urge": None,
            "confidence": 50
        }
        st.session_state.timer_start = None
        st.session_state.response_text = ""


# ============================================================================
# SCREEN RENDERING FUNCTIONS
# ============================================================================

def render_airlock_screen(streak: int, rank_info: Dict) -> None:
    """
    Renders the Airlock screen with current streak and rank.
    Entry point that displays streak and prepares user for workout.
    
    Args:
        streak: Current consecutive day count
        rank_info: Dictionary with rank information
    """
    st.title("MANUAL")
    st.markdown("---")
    
    # Display colorful brain visualization
    import streamlit.components.v1 as components
    
    with open('brain_airlock.html', 'r') as f:
        html_content = f.read()
    
    components.html(html_content, height=400)
    
    st.markdown("---")
    
    # Display rank with color
    rank_name = rank_info["name"]
    rank_color = rank_info["color"]
    manual_days = rank_info["manual_days"]
    
    st.markdown(f'<div style="text-align: center;"><p style="color: {rank_color}; font-size: 2.5rem; font-weight: 700; letter-spacing: 0.2rem; margin: 0;">{rank_name}</p><p style="color: #888; font-size: 1rem; margin-top: 0.5rem;">{manual_days} Manual Days</p></div>', unsafe_allow_html=True)
    
    # Show progress to next rank if applicable
    if rank_info["next_rank"]:
        st.markdown(f"<p style='text-align: center; color: #888; font-size: 0.9rem;'>{rank_info['days_to_next']} days to {rank_info['next_rank']}</p>", unsafe_allow_html=True)
    
    st.markdown("---")
    
    # Display streak count with proper formatting
    if streak == 0:
        st.markdown("### CURRENT STREAK: 0 Days")
    else:
        st.markdown(f"### CURRENT STREAK: {streak} Days")
    
    st.markdown("---")
    
    # Show readiness prompt
    st.markdown("### Are you ready to think?")
    st.markdown("")
    
    # Confirmation button
    if st.button("BEGIN WORKOUT", use_container_width=True):
        SessionStateManager.advance_to_screen("workout")
        st.rerun()


def render_workout_screen(prompt_library: PromptLibrary) -> None:
    """
    Renders the Workout screen with timer and input.
    Presents cognitive prompt with 3-minute timer and text input.
    
    Args:
        prompt_library: PromptLibrary instance for getting prompts
    """
    st.title("MANUAL")
    st.markdown("---")
    
    # Initialize workout data if not set
    if st.session_state.workout_data["prompt"] is None:
        prompt_data = prompt_library.get_random_prompt()
        st.session_state.workout_data["prompt"] = prompt_data["prompt"]
        st.session_state.workout_data["target"] = prompt_data["target"]
        st.session_state.workout_data["start_time"] = time.time()
    
    # Display mission parameters
    st.markdown(f"**MISSION PARAMETERS:** {st.session_state.workout_data['target']}")
    st.markdown("---")
    
    # Display prompt
    st.markdown(f"### {st.session_state.workout_data['prompt']}")
    st.markdown("---")
    
    # Calculate time remaining
    elapsed = time.time() - st.session_state.workout_data["start_time"]
    time_remaining = max(0, 180 - int(elapsed))
    
    # Format timer as MM:SS
    minutes = time_remaining // 60
    seconds = time_remaining % 60
    timer_display = f"{minutes:02d}:{seconds:02d}"
    
    # Display timer
    st.markdown(f"### TIME REMAINING: {timer_display}")
    st.markdown("")
    
    # Check if timer expired
    timer_expired = time_remaining <= 0
    
    # Text input area
    if timer_expired:
        st.markdown("**TIME'S UP - Moving to reflection...**")
        # Store response and advance
        st.session_state.response_text = st.session_state.workout_data["response_text"]
        SessionStateManager.advance_to_screen("mirror")
        time.sleep(1)
        st.rerun()
    else:
        # Active text input
        response = st.text_area(
            "Your response:",
            value=st.session_state.workout_data["response_text"],
            height=300,
            key="workout_input",
            placeholder="Begin writing your thoughts..."
        )
        
        # Update stored response
        st.session_state.workout_data["response_text"] = response
        
        # Manual submit button
        col1, col2 = st.columns([3, 1])
        with col2:
            if st.button("SUBMIT", use_container_width=True):
                st.session_state.response_text = response
                SessionStateManager.advance_to_screen("mirror")
                st.rerun()
        
        # Auto-refresh to update timer
        time.sleep(0.1)
        st.rerun()


def render_mirror_screen(data_store: DataStore) -> None:
    """
    Renders the Mirror audit screen.
    Self-audit interface for cognitive independence assessment.
    
    Args:
        data_store: DataStore instance for saving workout data
    """
    st.title("MANUAL")
    st.markdown("---")
    
    # Display user's response in read-only format
    st.markdown("### YOUR RESPONSE:")
    st.markdown("")
    
    # Show response text
    response_text = st.session_state.response_text
    st.text_area(
        "",
        value=response_text,
        height=200,
        disabled=True,
        key="mirror_response"
    )
    
    st.markdown("---")
    
    # AI urge question
    st.markdown("### Did you feel the urge to open ChatGPT?")
    st.markdown("")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("YES", use_container_width=True, key="urge_yes"):
            st.session_state.audit_data["ai_urge"] = True
    with col2:
        if st.button("NO", use_container_width=True, key="urge_no"):
            st.session_state.audit_data["ai_urge"] = False
    
    # Show current selection
    if st.session_state.audit_data["ai_urge"] is not None:
        urge_text = "YES" if st.session_state.audit_data["ai_urge"] else "NO"
        st.markdown(f"**Selected: {urge_text}**")
    
    st.markdown("---")
    
    # Confidence slider
    st.markdown("### How much of this is 100% you?")
    st.markdown("")
    
    confidence = st.slider(
        "Confidence (%)",
        min_value=0,
        max_value=100,
        value=st.session_state.audit_data["confidence"],
        step=1,
        key="confidence_slider"
    )
    st.session_state.audit_data["confidence"] = confidence
    
    st.markdown("---")
    
    # Complete button (only enabled if AI urge is answered)
    if st.session_state.audit_data["ai_urge"] is not None:
        if st.button("COMPLETE AUDIT", use_container_width=True):
            # Calculate day type
            ai_urge = st.session_state.audit_data["ai_urge"]
            confidence_val = st.session_state.audit_data["confidence"]
            day_type = DayTypeClassifier.classify_day(ai_urge, confidence_val)
            
            # Create workout record
            workout_record = {
                "timestamp": datetime.now().isoformat(),
                "date": datetime.now().date().isoformat(),
                "prompt": st.session_state.workout_data["prompt"],
                "target": st.session_state.workout_data.get("target", "General Cognitive Processing"),
                "response_text": response_text,
                "time_taken": int(time.time() - st.session_state.workout_data["start_time"]),
                "ai_urge": ai_urge,
                "confidence": confidence_val,
                "day_type": day_type
            }
            
            # Save workout record
            data_store.save_workout(workout_record)
            
            # Update streak
            workout_history = data_store.get_workout_history()
            new_streak = StreakCalculator.calculate_current_streak(workout_history)
            data_store.update_streak(new_streak)
            
            # Advance to Data screen
            SessionStateManager.advance_to_screen("data")
            st.rerun()
    else:
        st.markdown("**Please answer the AI urge question to continue**")


def render_data_screen(streak: int, workout_history: List[Dict]) -> None:
    """
    Renders the Data visualization screen.
    Visualization of historical performance and streak data.
    
    Args:
        streak: Current streak count
        workout_history: List of workout records
    """
    st.title("MANUAL")
    st.markdown("---")
    
    # Display current streak
    st.markdown(f"### CURRENT STREAK: {streak} Days")
    st.markdown("---")
    
    # Check if history exists
    if not workout_history:
        st.markdown("### NO DATA YET")
        st.markdown("")
        st.markdown("Complete your first workout to see your progress.")
    else:
        # Prepare data for visualization
        manual_days = []
        passenger_days = []
        dates = []
        
        # Process workout history
        for record in workout_history:
            date_str = record.get("date", "")
            day_type = record.get("day_type", "passenger")
            
            if date_str:
                dates.append(date_str)
                if day_type == "manual":
                    manual_days.append(1)
                    passenger_days.append(0)
                else:
                    manual_days.append(0)
                    passenger_days.append(1)
        
        # Aggregate by date (in case multiple workouts per day)
        from collections import defaultdict
        date_aggregates = defaultdict(lambda: {"manual": 0, "passenger": 0})
        
        for i, date in enumerate(dates):
            if manual_days[i] == 1:
                date_aggregates[date]["manual"] = 1
            else:
                date_aggregates[date]["passenger"] = 1
        
        # Sort by date
        sorted_dates = sorted(date_aggregates.keys())
        
        # Prepare chart data
        chart_data = {
            "Date": sorted_dates,
            "Manual Days": [date_aggregates[d]["manual"] for d in sorted_dates],
            "Passenger Days": [date_aggregates[d]["passenger"] for d in sorted_dates]
        }
        
        # Display statistics with color coding
        total_manual = sum(chart_data["Manual Days"])
        total_passenger = sum(chart_data["Passenger Days"])
        total_days = len(sorted_dates)
        
        st.markdown("### PERFORMANCE SUMMARY")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Days", total_days)
        with col2:
            st.markdown(f'<div style="background-color: #1a1a1a; padding: 1rem; border: 2px solid #2d5016; border-radius: 4px;"><p style="color: #888; font-size: 0.9rem; text-transform: uppercase; letter-spacing: 0.1rem; margin: 0;">MANUAL DAYS</p><p style="color: #4ade80; font-size: 2rem; font-weight: 700; margin: 0.5rem 0 0 0;">{total_manual}</p></div>', unsafe_allow_html=True)
        with col3:
            st.markdown(f'<div style="background-color: #1a1a1a; padding: 1rem; border: 2px solid #7f1d1d; border-radius: 4px;"><p style="color: #888; font-size: 0.9rem; text-transform: uppercase; letter-spacing: 0.1rem; margin: 0;">PASSENGER DAYS</p><p style="color: #f87171; font-size: 2rem; font-weight: 700; margin: 0.5rem 0 0 0;">{total_passenger}</p></div>', unsafe_allow_html=True)
        
        st.markdown("---")
        
        # Display Brain Visualization with Particles
        st.markdown("### COGNITIVE NETWORK")
        st.markdown("*Green dots = Manual days | Red dots = Passenger days*")
        
        # Create HTML visualization with particle brain
        import streamlit.components.v1 as components
        import json
        
        # Prepare data for HTML
        manual_json = json.dumps(chart_data["Manual Days"])
        passenger_json = json.dumps(chart_data["Passenger Days"])
        dates_json = json.dumps(sorted_dates)
        
        # Read HTML file
        with open('brain_particles.html', 'r') as f:
            html_content = f.read()
        
        # Inject data into HTML
        html_with_data = html_content.replace(
            "const manualDaysData = [1, 0, 1];",
            f"const manualDaysData = {manual_json};"
        ).replace(
            "const passengerDaysData = [0, 1, 0];",
            f"const passengerDaysData = {passenger_json};"
        ).replace(
            "const datesData = [];",
            f"const datesData = {dates_json};"
        )
        
        # Display HTML component
        components.html(html_with_data, height=520)
        
        st.markdown("---")
        
        # Display chart with custom colors
        st.markdown("### DAILY BREAKDOWN")
        
        # Create custom chart with Altair for color control
        import altair as alt
        import pandas as pd
        
        # Prepare data in long format for Altair
        chart_df = pd.DataFrame({
            'Date': sorted_dates * 2,
            'Count': chart_data["Manual Days"] + chart_data["Passenger Days"],
            'Type': ['Manual'] * len(sorted_dates) + ['Passenger'] * len(sorted_dates)
        })
        
        # Create chart with custom colors and black background
        chart = alt.Chart(chart_df).mark_bar().encode(
            x=alt.X('Date:N', title='Date', axis=alt.Axis(labelAngle=-45)),
            y=alt.Y('Count:Q', title='Days'),
            color=alt.Color('Type:N', 
                          scale=alt.Scale(
                              domain=['Manual', 'Passenger'],
                              range=['#4ade80', '#f87171']  # Green for Manual, Red for Passenger
                          ),
                          legend=alt.Legend(title="Day Type")),
            xOffset='Type:N'
        ).properties(
            height=300,
            background='#0a0a0a'
        ).configure_view(
            strokeWidth=0,
            fill='#0a0a0a'
        ).configure_axis(
            labelColor='#e0e0e0',
            titleColor='#ffffff',
            gridColor='#333333',
            domainColor='#333333'
        ).configure_legend(
            labelColor='#e0e0e0',
            titleColor='#ffffff',
            fillColor='#1a1a1a',
            strokeColor='#333333'
        )
        
        st.altair_chart(chart, use_container_width=True)
    
    st.markdown("---")
    
    # Exit/Restart buttons
    col1, col2 = st.columns(2)
    with col1:
        if st.button("NEW WORKOUT", use_container_width=True):
            SessionStateManager.reset_session()
            st.rerun()
    with col2:
        if st.button("EXIT", use_container_width=True):
            st.markdown("**Thank you for staying MANUAL**")
            st.stop()


# Enhanced dark mode CSS styling
DARK_THEME = """
<style>
    /* Global Styles */
    body {
        background-color: #0a0a0a;
        color: #e0e0e0;
        font-family: 'Courier New', 'Consolas', monospace;
    }
    
    .stApp {
        background-color: #0a0a0a;
        max-width: 900px;
        margin: 0 auto;
    }
    
    /* Typography */
    h1 {
        font-family: 'Courier New', monospace;
        color: #ffffff;
        font-size: 3.5rem !important;
        font-weight: 700 !important;
        letter-spacing: 0.3rem;
        text-align: center;
        margin-bottom: 2rem !important;
        text-shadow: 0 0 20px rgba(255, 255, 255, 0.3);
    }
    
    h2, h3 {
        font-family: 'Courier New', monospace;
        color: #ffffff;
        font-weight: 600 !important;
        letter-spacing: 0.15rem;
        margin-top: 1.5rem !important;
        margin-bottom: 1rem !important;
    }
    
    h3 {
        font-size: 1.3rem !important;
        color: #f0f0f0;
    }
    
    p, div, span, label {
        font-family: 'Courier New', monospace;
        color: #e0e0e0;
        line-height: 1.6;
    }
    
    .stMarkdown {
        color: #e0e0e0;
    }
    
    /* Horizontal Rules */
    hr {
        border: none;
        border-top: 2px solid #333;
        margin: 2rem 0;
        box-shadow: 0 1px 0 rgba(255, 255, 255, 0.1);
    }
    
    /* Buttons */
    .stButton>button {
        background-color: #1a1a1a;
        color: #ffffff;
        border: 2px solid #444;
        font-family: 'Courier New', monospace;
        font-size: 1.1rem;
        font-weight: 600;
        padding: 16px 32px;
        letter-spacing: 0.1rem;
        transition: all 0.3s ease;
        text-transform: uppercase;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.3);
    }
    
    .stButton>button:hover {
        background-color: #2a2a2a;
        border: 2px solid #666;
        box-shadow: 0 6px 12px rgba(0, 0, 0, 0.5);
        transform: translateY(-2px);
        color: #ffffff;
    }
    
    .stButton>button:active {
        transform: translateY(0);
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.3);
    }
    
    /* Text Input & Text Area */
    .stTextInput>div>div>input, 
    .stTextArea>div>div>textarea {
        background-color: #1a1a1a;
        color: #e0e0e0;
        border: 2px solid #333;
        font-family: 'Courier New', monospace;
        font-size: 1rem;
        padding: 12px;
        transition: border-color 0.3s ease;
    }
    
    .stTextInput>div>div>input:focus, 
    .stTextArea>div>div>textarea:focus {
        border-color: #666;
        box-shadow: 0 0 10px rgba(255, 255, 255, 0.1);
    }
    
    .stTextArea>div>div>textarea {
        line-height: 1.8;
    }
    
    /* Slider */
    .stSlider>div>div>div>div {
        background-color: #444;
    }
    
    .stSlider>div>div>div>div>div {
        background-color: #ffffff;
    }
    
    .stSlider>div>div>div>div>div>div {
        background-color: #ffffff;
        border: 2px solid #666;
    }
    
    /* Metrics */
    .stMetric {
        background-color: #1a1a1a;
        padding: 1rem;
        border: 1px solid #333;
        border-radius: 4px;
    }
    
    .stMetric label {
        color: #888 !important;
        font-size: 0.9rem !important;
        text-transform: uppercase;
        letter-spacing: 0.1rem;
    }
    
    .stMetric [data-testid="stMetricValue"] {
        color: #ffffff !important;
        font-size: 2rem !important;
        font-weight: 700 !important;
    }
    
    /* Charts */
    .stVegaLiteChart {
        background-color: #1a1a1a;
        border: 1px solid #333;
        padding: 1rem;
        border-radius: 4px;
    }
    
    /* Spacing */
    .block-container {
        padding-top: 3rem;
        padding-bottom: 3rem;
    }
    
    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
</style>
"""


def main():
    """Main application entry point"""
    # Set page config (must be first Streamlit command)
    st.set_page_config(
        page_title="MANUAL",
        page_icon="🧠",
        layout="centered",
        initial_sidebar_state="collapsed"
    )
    
    # Apply dark theme
    st.markdown(DARK_THEME, unsafe_allow_html=True)
    
    # Initialize session state
    SessionStateManager.initialize_session()
    
    # Initialize data store and prompt library
    data_store = DataStore()
    prompt_library = PromptLibrary()
    
    # Load user data and calculate streak
    user_data = data_store.load_user_data()
    workout_history = user_data.get("workout_history", [])
    current_streak = StreakCalculator.calculate_current_streak(workout_history)
    
    # Calculate rank
    rank_info = RankCalculator.calculate_rank(workout_history)
    
    # Update streak in storage if changed
    if current_streak != user_data.get("streak", 0):
        data_store.update_streak(current_streak)
    
    # Route to appropriate screen
    current_screen = SessionStateManager.get_current_screen()
    
    if current_screen == "airlock":
        render_airlock_screen(current_streak, rank_info)
    elif current_screen == "workout":
        render_workout_screen(prompt_library)
    elif current_screen == "mirror":
        render_mirror_screen(data_store)
    elif current_screen == "data":
        render_data_screen(current_streak, workout_history)


if __name__ == "__main__":
    main()

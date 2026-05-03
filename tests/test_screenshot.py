import pytest
import sys
import os
from pathlib import Path
from unittest.mock import patch, MagicMock, call, PropertyMock
from typing import List, Tuple, Dict, Any
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent.parent))

from screenshot import (
    SelectionState,
    HistoryStack,
    ResizeHandle,
    Annotation,
    AnnotationType,
    ToolType
)


class TestSelectionState:
    
    def test_initialization(self):
        state = SelectionState()
        assert state.x1 == 0
        assert state.y1 == 0
        assert state.x2 == 0
        assert state.y2 == 0
        assert state.is_selected == False
    
    def test_width_height(self):
        state = SelectionState()
        state.x1 = 10
        state.y1 = 20
        state.x2 = 110
        state.y2 = 220
        
        assert state.width == 100
        assert state.height == 200
    
    def test_min_max_coordinates(self):
        state = SelectionState()
        state.x1 = 100
        state.y1 = 200
        state.x2 = 50
        state.y2 = 100
        
        assert state.min_x == 50
        assert state.max_x == 100
        assert state.min_y == 100
        assert state.max_y == 200
    
    def test_contains(self):
        state = SelectionState()
        state.x1 = 10
        state.y1 = 10
        state.x2 = 100
        state.y2 = 100
        state.is_selected = True
        
        assert state.contains(50, 50) == True
        assert state.contains(5, 50) == False
        assert state.contains(105, 50) == False
        assert state.contains(50, 5) == False
        assert state.contains(50, 105) == False
    
    def test_contains_with_padding(self):
        state = SelectionState()
        state.x1 = 10
        state.y1 = 10
        state.x2 = 100
        state.y2 = 100
        state.is_selected = True
        
        assert state.contains(5, 50, padding=10) == True
        assert state.contains(105, 50, padding=10) == True
        assert state.contains(50, 5, padding=10) == True
        assert state.contains(50, 105, padding=10) == True
    
    def test_to_tuple(self):
        state = SelectionState()
        state.x1 = 100
        state.y1 = 200
        state.x2 = 50
        state.y2 = 100
        
        result = state.to_tuple()
        assert result == (50, 100, 100, 200)


class TestHistoryStack:
    
    def test_initialization(self):
        stack = HistoryStack(max_size=10)
        assert stack._stack == []
        assert stack._current_index == -1
        assert stack._max_size == 10
    
    def test_push_first_state(self):
        stack = HistoryStack()
        annotation = Annotation(type=AnnotationType.RECTANGLE, points=[(0,0), (10,10)], color="#ff0000", width=3)
        state = [annotation]
        
        stack.push(state)
        
        assert len(stack._stack) == 1
        assert stack._current_index == 0
    
    def test_push_multiple_states(self):
        stack = HistoryStack()
        
        for i in range(5):
            annotation = Annotation(type=AnnotationType.RECTANGLE, points=[(i,i), (i+10,i+10)], color="#ff0000", width=3)
            stack.push([annotation])
        
        assert len(stack._stack) == 5
        assert stack._current_index == 4
    
    def test_push_truncates_future_history(self):
        stack = HistoryStack()
        
        for i in range(5):
            annotation = Annotation(type=AnnotationType.RECTANGLE, points=[(i,i), (i+10,i+10)], color="#ff0000", width=3)
            stack.push([annotation])
        
        stack.undo()
        stack.undo()
        
        assert stack._current_index == 2
        
        new_annotation = Annotation(type=AnnotationType.ARROW, points=[(100,100), (200,200)], color="#00ff00", width=3)
        stack.push([new_annotation])
        
        assert len(stack._stack) == 4
        assert stack._current_index == 3
    
    def test_push_respects_max_size(self):
        stack = HistoryStack(max_size=3)
        
        for i in range(5):
            annotation = Annotation(type=AnnotationType.RECTANGLE, points=[(i,i), (i+10,i+10)], color="#ff0000", width=3)
            stack.push([annotation])
        
        assert len(stack._stack) == 3
        assert stack._current_index == 2
    
    def test_undo_from_start(self):
        stack = HistoryStack()
        result = stack.undo()
        assert result is None
    
    def test_undo_single_state(self):
        stack = HistoryStack()
        annotation = Annotation(type=AnnotationType.RECTANGLE, points=[(0,0), (10,10)], color="#ff0000", width=3)
        stack.push([annotation])
        
        result = stack.undo()
        assert result is None
    
    def test_undo_multiple_states(self):
        stack = HistoryStack()
        
        annotations = []
        for i in range(3):
            annotation = Annotation(type=AnnotationType.RECTANGLE, points=[(i*10,i*10), (i*10+10,i*10+10)], color="#ff0000", width=3)
            annotations.append(annotation)
            stack.push([annotation])
        
        assert stack._current_index == 2
        
        result = stack.undo()
        assert result is not None
        assert stack._current_index == 1
        
        result = stack.undo()
        assert result is not None
        assert stack._current_index == 0
        
        result = stack.undo()
        assert result is None
        assert stack._current_index == 0
    
    def test_redo_from_start(self):
        stack = HistoryStack()
        result = stack.redo()
        assert result is None
    
    def test_redo_after_undo(self):
        stack = HistoryStack()
        
        for i in range(3):
            annotation = Annotation(type=AnnotationType.RECTANGLE, points=[(i*10,i*10), (i*10+10,i*10+10)], color="#ff0000", width=3)
            stack.push([annotation])
        
        stack.undo()
        stack.undo()
        
        assert stack._current_index == 0
        
        result = stack.redo()
        assert result is not None
        assert stack._current_index == 1
        
        result = stack.redo()
        assert result is not None
        assert stack._current_index == 2
        
        result = stack.redo()
        assert result is None
        assert stack._current_index == 2
    
    def test_can_undo(self):
        stack = HistoryStack()
        assert stack.can_undo() == False
        
        annotation = Annotation(type=AnnotationType.RECTANGLE, points=[(0,0), (10,10)], color="#ff0000", width=3)
        stack.push([annotation])
        
        assert stack.can_undo() == False
        
        stack.push([annotation])
        
        assert stack.can_undo() == True
    
    def test_can_redo(self):
        stack = HistoryStack()
        assert stack.can_redo() == False
        
        for i in range(3):
            annotation = Annotation(type=AnnotationType.RECTANGLE, points=[(i*10,i*10), (i*10+10,i*10+10)], color="#ff0000", width=3)
            stack.push([annotation])
        
        assert stack.can_redo() == False
        
        stack.undo()
        
        assert stack.can_redo() == True
    
    def test_clear(self):
        stack = HistoryStack()
        
        for i in range(5):
            annotation = Annotation(type=AnnotationType.RECTANGLE, points=[(i,i), (i+10,i+10)], color="#ff0000", width=3)
            stack.push([annotation])
        
        assert len(stack._stack) == 5
        
        stack.clear()
        
        assert stack._stack == []
        assert stack._current_index == -1


class TestResizeHandle:
    
    def test_initialization(self):
        handle = ResizeHandle(position="nw", size=10)
        assert handle.position == "nw"
        assert handle.size == 10
        assert handle.canvas_id is None
        assert handle.x == 0
        assert handle.y == 0
    
    def test_get_cursor(self):
        cursors = {
            "nw": "top_left_corner",
            "n": "top_side",
            "ne": "top_right_corner",
            "w": "left_side",
            "e": "right_side",
            "sw": "bottom_left_corner",
            "s": "bottom_side",
            "se": "bottom_right_corner",
            "unknown": "cross"
        }
        
        for pos, expected_cursor in cursors.items():
            handle = ResizeHandle(position=pos)
            assert handle.get_cursor() == expected_cursor
    
    def test_contains(self):
        handle = ResizeHandle(position="nw", size=10)
        handle.x = 100
        handle.y = 100
        
        assert handle.contains(100, 100) == True
        assert handle.contains(105, 105) == True
        assert handle.contains(95, 95) == True
        assert handle.contains(90, 90) == False
        assert handle.contains(110, 110) == False
    
    def test_get_rect(self):
        handle = ResizeHandle(position="nw", size=8)
        handle.x = 100
        handle.y = 200
        
        rect = handle.get_rect()
        assert rect == (96, 196, 104, 204)


class TestAnnotation:
    
    def test_rectangle_annotation(self):
        annotation = Annotation(
            type=AnnotationType.RECTANGLE,
            points=[(0, 0), (100, 100)],
            color="#ff0000",
            width=3
        )
        
        assert annotation.type == AnnotationType.RECTANGLE
        assert annotation.points == [(0, 0), (100, 100)]
        assert annotation.color == "#ff0000"
        assert annotation.width == 3
        assert annotation.canvas_ids == []
    
    def test_arrow_annotation(self):
        annotation = Annotation(
            type=AnnotationType.ARROW,
            points=[(50, 50), (150, 150)],
            color="#00ff00",
            width=2
        )
        
        assert annotation.type == AnnotationType.ARROW
        assert annotation.points == [(50, 50), (150, 150)]
    
    def test_pencil_annotation(self):
        annotation = Annotation(
            type=AnnotationType.PENCIL,
            points=[(0, 0), (10, 10), (20, 5), (30, 15)],
            color="#0000ff",
            width=2
        )
        
        assert annotation.type == AnnotationType.PENCIL
        assert len(annotation.points) == 4
    
    def test_text_annotation(self):
        annotation = Annotation(
            type=AnnotationType.TEXT,
            points=[(100, 100)],
            color="#ff00ff",
            width=16,
            text="Test Text",
            font_size=16
        )
        
        assert annotation.type == AnnotationType.TEXT
        assert annotation.text == "Test Text"
        assert annotation.font_size == 16
    
    def test_mosaic_annotation(self):
        annotation = Annotation(
            type=AnnotationType.MOSAIC,
            points=[(50, 50), (150, 150)],
            color="",
            width=0,
            mosaic_block=12
        )
        
        assert annotation.type == AnnotationType.MOSAIC
        assert annotation.mosaic_block == 12


class TestToolType:
    
    def test_tool_type_values(self):
        assert ToolType.SELECT.value == "select"
        assert ToolType.RECTANGLE.value == "rectangle"
        assert ToolType.ARROW.value == "arrow"
        assert ToolType.PENCIL.value == "pencil"
        assert ToolType.TEXT.value == "text"
        assert ToolType.MOSAIC.value == "mosaic"
    
    def test_tool_type_members(self):
        assert len(list(ToolType)) == 6


class TestAnnotationType:
    
    def test_annotation_type_values(self):
        assert AnnotationType.RECTANGLE.value == "rectangle"
        assert AnnotationType.ARROW.value == "arrow"
        assert AnnotationType.PENCIL.value == "pencil"
        assert AnnotationType.TEXT.value == "text"
        assert AnnotationType.MOSAIC.value == "mosaic"
    
    def test_annotation_type_members(self):
        assert len(list(AnnotationType)) == 5


class TestHistoryScenarios:
    
    def test_undo_redo_cycle(self):
        stack = HistoryStack()
        
        state1 = [Annotation(type=AnnotationType.RECTANGLE, points=[(0,0), (10,10)], color="#ff0000", width=3)]
        state2 = [
            Annotation(type=AnnotationType.RECTANGLE, points=[(0,0), (10,10)], color="#ff0000", width=3),
            Annotation(type=AnnotationType.ARROW, points=[(50,50), (100,100)], color="#00ff00", width=2)
        ]
        state3 = [
            Annotation(type=AnnotationType.RECTANGLE, points=[(0,0), (10,10)], color="#ff0000", width=3),
            Annotation(type=AnnotationType.ARROW, points=[(50,50), (100,100)], color="#00ff00", width=2),
            Annotation(type=AnnotationType.TEXT, points=[(20,20)], color="#0000ff", width=16, text="Test")
        ]
        
        stack.push(state1)
        stack.push(state2)
        stack.push(state3)
        
        assert stack._current_index == 2
        assert stack.can_undo() == True
        assert stack.can_redo() == False
        
        result = stack.undo()
        assert len(result) == 2
        assert stack._current_index == 1
        assert stack.can_undo() == True
        assert stack.can_redo() == True
        
        result = stack.redo()
        assert len(result) == 3
        assert stack._current_index == 2
        assert stack.can_undo() == True
        assert stack.can_redo() == False
    
    def test_push_creates_deep_copy(self):
        stack = HistoryStack()
        
        annotation = Annotation(type=AnnotationType.RECTANGLE, points=[(0,0), (10,10)], color="#ff0000", width=3)
        state = [annotation]
        stack.push(state)
        
        annotation.points = [(100, 100), (200, 200)]
        
        saved_state = stack._stack[0]
        assert saved_state[0].points == [(0, 0), (10, 10)]

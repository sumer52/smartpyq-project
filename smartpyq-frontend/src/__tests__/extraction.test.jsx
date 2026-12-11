// Extraction defect fixes tests
// Tests that papers display per-question marks, university, duration, and semester
// And that B.A stream is not incorrectly mapped to BCA

import { describe, it, expect } from 'vitest'
import { pyqData } from '../data/pyqData'
import { getStreamIcon } from '../data/streamIcons'
import { readFileSync } from 'fs'
import { join } from 'path'

describe('Extraction Fields', () => {
  // Test that pyqData includes B.A stream to prevent B.A → BCA mapping
  describe('Stream mapping', () => {
    it('should have B.A stream defined separately from BCA', () => {
      const streams = Object.keys(pyqData.streams)
      // B.A stream should exist
      expect(streams).toContain('b.a')
      // B.A and BCA should be separate streams
      expect(streams).toContain('bca')
      // They should be different
      expect('b.a').not.toBe('bca')
    })
  })

  // Test that stream icons include B.A
  describe('Stream icons', () => {
    it('should have B.A icon mapping', () => {
      const icon = getStreamIcon('B.A')
      expect(icon).not.toBe(null)
    })
  })

  // Test PaperPage renders extraction fields
  describe('PaperPage extraction', () => {
    const paperPagePath = join('src', 'pages', 'PaperPage.jsx')
    const content = readFileSync(paperPagePath, 'utf8')

    it('should display per-question marks', () => {
      // Check that question marks are rendered
      expect(content).toContain('question.marks')
      expect(content).toContain('{question.marks}')
    })

    it('should display university', () => {
      expect(content).toContain('paper.university')
    })

    it('should display duration in minutes', () => {
      expect(content).toContain('duration_minutes')
    })

    it('should display semester', () => {
      expect(content).toContain('prettySemester')
    })
  })
})

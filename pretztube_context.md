# Pretztube - Context File for Claude Code

## Project Overview
Pretztube is a distraction-free YouTube video viewer web application that provides a clean, minimal interface for watching YouTube videos without the typical distractions like comments, recommended videos, and other UI clutter.

## Project Goals
- Create a minimal, distraction-free YouTube viewing experience
- Remove visual clutter and distracting elements from the standard YouTube interface
- Provide essential video controls without unnecessary features
- Maintain fast loading times and responsive design

## Current Architecture

### Technology Stack
- **Frontend**: HTML, CSS, JavaScript (vanilla)
- **Video Embedding**: YouTube Embed API
- **Styling**: Custom CSS for minimal design
- **Responsive**: Mobile-first design approach

### Key Features
- Clean video player interface
- Essential playback controls
- Responsive design for all screen sizes
- Fast loading with minimal dependencies
- URL-based video loading (YouTube video ID extraction)

## File Structure
```
pretz-tube/
├── index.html          # Main application file
├── styles.css          # Styling and layout
├── script.js           # Core JavaScript functionality
├── README.md           # Project documentation
└── .gitignore         # Git ignore file
```

## Core Functionality

### Video Loading
- Accepts YouTube URLs or video IDs
- Extracts video ID from various YouTube URL formats
- Loads videos using YouTube's embed iframe API
- Error handling for invalid URLs or unavailable videos

### User Interface
- Minimal design with focus on the video content
- Clean input field for URL entry
- Responsive video player that adapts to screen size
- Essential controls only (play, pause, volume, fullscreen)

### Current Challenges
- **Embedded Links Limitation**: Working on implementing embedded links within the video interface while maintaining the distraction-free experience
- Need to find ways to include relevant links without cluttering the interface
- Balancing functionality with minimalism

## Development Guidelines

### Code Style
- Use semantic HTML5 elements
- Follow mobile-first CSS approach
- Keep JavaScript modular and well-commented
- Maintain accessibility standards (ARIA labels, keyboard navigation)
- Prioritize performance and minimal dependencies

### Design Principles
- **Minimalism**: Every UI element should serve a purpose
- **Focus**: The video should be the primary focus
- **Performance**: Fast loading and smooth interactions
- **Accessibility**: Usable by everyone, including screen readers
- **Responsiveness**: Works well on all device sizes

## Common Tasks and Patterns

### Adding New Features
1. Maintain the minimal design aesthetic
2. Test across different screen sizes
3. Ensure accessibility compliance
4. Keep performance impact minimal
5. Document any new functionality

### URL Handling
The app handles various YouTube URL formats:
- `https://www.youtube.com/watch?v=VIDEO_ID`
- `https://youtu.be/VIDEO_ID`
- `https://www.youtube.com/embed/VIDEO_ID`
- Direct video ID input

### Video Embedding Best Practices
- Use YouTube's privacy-enhanced mode (`youtube-nocookie.com`)
- Include appropriate iframe parameters for minimal UI
- Handle loading states and errors gracefully
- Implement proper aspect ratio maintenance

## Current Issues and Improvements

### Known Issues
- Embedded links functionality needs implementation
- Mobile keyboard handling could be improved
- Loading indicators could be more polished

### Planned Improvements
- Enhanced embedded links system
- Better error messaging
- Keyboard shortcuts
- Video history/favorites (optional)
- Dark/light theme toggle

## Testing Considerations
- Test with various YouTube URL formats
- Verify responsive behavior on different screen sizes
- Check keyboard navigation accessibility
- Test with screen readers
- Validate performance on slower connections

## Deployment
- Static site hosting (GitHub Pages, Netlify, Vercel)
- No server-side requirements
- Minimal build process needed

## Contributing Guidelines
- Maintain the minimal design philosophy
- Test thoroughly across devices and browsers
- Follow existing code patterns and structure
- Document any significant changes
- Consider accessibility in all modifications

## External Dependencies
- YouTube Embed API (via iframe)
- No other external JavaScript libraries (intentional for performance)

## Browser Support
- Modern browsers (Chrome, Firefox, Safari, Edge)
- Mobile browsers (iOS Safari, Chrome Mobile)
- Progressive enhancement for older browsers

---

This context file should be updated as the project evolves and new features are added. It serves as a reference for anyone working on the Pretztube codebase to understand the project's goals, structure, and development practices.
"""
Delta Engine - Chrono-Pivot time-series identity tracking and comparison.

Queries MongoDB for the same target across different timestamps and generates
detailed diff reports showing how identity data has evolved over time.
"""

import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from collections import defaultdict

from motor.motor_asyncio import AsyncIOMotorClient

logger = logging.getLogger(__name__)


class DeltaEngine:
    """
    Time-series identity tracking and delta analysis.
    
    Features:
    - Query intel_objects by target_id across timestamps
    - Compare physical attributes over time
    - Track metadata changes (photos, locations, associations)
    - Calculate confidence score deltas
    - Generate markdown formatted diff reports with colors
    - Send reports to Kitty terminal
    """
    
    def __init__(self, mongo_uri: str, database_name: str = "Nexus"):
        """
        Initialize Delta Engine.
        
        Args:
            mongo_uri: MongoDB connection string
            database_name: Database name
        """
        self.mongo_uri = mongo_uri
        self.database_name = database_name
        self.client: Optional[AsyncIOMotorClient] = None
        self.db = None
    
    async def connect(self):
        """Connect to MongoDB."""
        if not self.client:
            self.client = AsyncIOMotorClient(self.mongo_uri)
            self.db = self.client[self.database_name]
            logger.info("DeltaEngine connected to MongoDB")
    
    async def analyze_target_timeline(
        self,
        target_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Analyze a target's timeline across all snapshots.
        
        Args:
            target_id: Target identifier
            start_date: Optional start date filter
            end_date: Optional end date filter
        
        Returns:
            Dict containing timeline analysis
        """
        await self.connect()
        
        # Query all snapshots for this target
        query = {"intel_object_id": target_id}
        
        cursor = self.db["3d_snapshots"].find(query).sort("created_at", 1)
        
        snapshots = []
        async for doc in cursor:
            # Filter by date if specified
            created_at = doc.get("created_at")
            
            if start_date and created_at < start_date:
                continue
            if end_date and created_at > end_date:
                continue
            
            snapshots.append(doc)
        
        if len(snapshots) < 2:
            return {
                "target_id": target_id,
                "snapshot_count": len(snapshots),
                "message": "Need at least 2 snapshots for delta analysis"
            }
        
        # Perform delta analysis
        deltas = self._calculate_deltas(snapshots)
        
        return {
            "target_id": target_id,
            "snapshot_count": len(snapshots),
            "time_span_days": (snapshots[-1]["created_at"] - snapshots[0]["created_at"]).days,
            "first_snapshot": snapshots[0]["snapshot_id"],
            "latest_snapshot": snapshots[-1]["snapshot_id"],
            "deltas": deltas
        }
    
    def _calculate_deltas(self, snapshots: List[Dict]) -> Dict[str, Any]:
        """Calculate deltas between snapshots."""
        
        deltas = {
            "physical_changes": [],
            "metadata_changes": [],
            "confidence_deltas": [],
            "photo_additions": [],
            "quality_progression": []
        }
        
        # Compare each consecutive pair
        for i in range(len(snapshots) - 1):
            prev = snapshots[i]
            curr = snapshots[i + 1]
            
            # Physical changes (from Gemini analysis)
            if prev.get("gemini_analysis") and curr.get("gemini_analysis"):
                physical = self._compare_physical(
                    prev["gemini_analysis"],
                    curr["gemini_analysis"],
                    prev["created_at"],
                    curr["created_at"]
                )
                if physical:
                    deltas["physical_changes"].extend(physical)
            
            # Metadata changes
            metadata = self._compare_metadata(prev, curr)
            if metadata:
                deltas["metadata_changes"].extend(metadata)
            
            # Confidence deltas
            prev_conf = prev.get("gemini_analysis", {}).get("confidence_score", 0)
            curr_conf = curr.get("gemini_analysis", {}).get("confidence_score", 0)
            
            if prev_conf > 0 and curr_conf > 0:
                delta = curr_conf - prev_conf
                deltas["confidence_deltas"].append({
                    "from_snapshot": prev["snapshot_id"],
                    "to_snapshot": curr["snapshot_id"],
                    "delta": delta,
                    "direction": "↑" if delta > 0 else "↓" if delta < 0 else "→"
                })
            
            # Photo additions
            prev_photos = set(prev.get("source_photo_ids", []))
            curr_photos = set(curr.get("source_photo_ids", []))
            new_photos = curr_photos - prev_photos
            
            if new_photos:
                deltas["photo_additions"].append({
                    "snapshot": curr["snapshot_id"],
                    "new_photo_count": len(new_photos),
                    "photos": list(new_photos)
                })
            
            # Quality progression
            prev_quality = prev.get("quality", "unknown")
            curr_quality = curr.get("quality", "unknown")
            
            if prev_quality != curr_quality:
                deltas["quality_progression"].append({
                    "from": prev_quality,
                    "to": curr_quality,
                    "snapshot": curr["snapshot_id"]
                })
        
        return deltas
    
    def _compare_physical(
        self,
        prev_analysis: Dict,
        curr_analysis: Dict,
        prev_date: datetime,
        curr_date: datetime
    ) -> List[Dict]:
        """Compare physical attributes between analyses."""
        
        changes = []
        
        # Head shape change (unlikely but check)
        if prev_analysis.get("head_shape") != curr_analysis.get("head_shape"):
            changes.append({
                "type": "head_shape",
                "from": prev_analysis.get("head_shape"),
                "to": curr_analysis.get("head_shape"),
                "note": "Head shape classification changed (likely due to photo angle)"
            })
        
        # Skin tone change
        prev_tone = prev_analysis.get("skin_tone_hex", "")
        curr_tone = curr_analysis.get("skin_tone_hex", "")
        
        if prev_tone != curr_tone:
            changes.append({
                "type": "skin_tone",
                "from": prev_tone,
                "to": curr_tone,
                "note": "Skin tone appearance changed (lighting/tan/makeup)"
            })
        
        # Identifying marks (new scars, tattoos, etc.)
        prev_marks = {m.get("description"): m for m in prev_analysis.get("identifying_marks", [])}
        curr_marks = {m.get("description"): m for m in curr_analysis.get("identifying_marks", [])}
        
        new_marks = set(curr_marks.keys()) - set(prev_marks.keys())
        
        for mark_desc in new_marks:
            mark = curr_marks[mark_desc]
            changes.append({
                "type": "new_identifying_mark",
                "mark_type": mark.get("type"),
                "description": mark_desc,
                "note": f"New {mark.get('type')} detected"
            })
        
        return changes
    
    def _compare_metadata(self, prev: Dict, curr: Dict) -> List[Dict]:
        """Compare metadata between snapshots."""
        
        changes = []
        
        # Case associations
        prev_case = prev.get("case_id")
        curr_case = curr.get("case_id")
        
        if prev_case != curr_case:
            changes.append({
                "type": "case_change",
                "from": prev_case,
                "to": curr_case
            })
        
        # Tag changes
        prev_tags = set(prev.get("tags", []))
        curr_tags = set(curr.get("tags", []))
        
        new_tags = curr_tags - prev_tags
        removed_tags = prev_tags - curr_tags
        
        if new_tags:
            changes.append({
                "type": "tags_added",
                "tags": list(new_tags)
            })
        
        if removed_tags:
            changes.append({
                "type": "tags_removed",
                "tags": list(removed_tags)
            })
        
        return changes
    
    def generate_markdown_report(self, analysis: Dict[str, Any]) -> str:
        """
        Generate markdown formatted delta report with ANSI colors.
        
        Args:
            analysis: Timeline analysis dict
        
        Returns:
            Markdown formatted report string
        """
        if analysis.get("snapshot_count", 0) < 2:
            return f"⚠️  **Insufficient data for {analysis['target_id']}**\n\nNeed at least 2 snapshots."
        
        # ANSI color codes
        BOLD = "\033[1m"
        RED = "\033[91m"
        GREEN = "\033[92m"
        YELLOW = "\033[93m"
        BLUE = "\033[94m"
        CYAN = "\033[96m"
        RESET = "\033[0m"
        
        report = []
        
        # Header
        report.append(f"{BOLD}{CYAN}╔══════════════════════════════════════════════════════╗{RESET}")
        report.append(f"{BOLD}{CYAN}║     CHRONO-PIVOT DELTA ANALYSIS REPORT              ║{RESET}")
        report.append(f"{BOLD}{CYAN}╚══════════════════════════════════════════════════════╝{RESET}\n")
        
        # Summary
        report.append(f"{BOLD}Target ID:{RESET} {analysis['target_id']}")
        report.append(f"{BOLD}Snapshots Analyzed:{RESET} {analysis['snapshot_count']}")
        report.append(f"{BOLD}Time Span:{RESET} {analysis['time_span_days']} days")
        report.append(f"{BOLD}First Snapshot:{RESET} {analysis['first_snapshot']}")
        report.append(f"{BOLD}Latest Snapshot:{RESET} {analysis['latest_snapshot']}\n")
        
        deltas = analysis.get("deltas", {})
        
        # Physical Changes Table
        if deltas.get("physical_changes"):
            report.append(f"{BOLD}{YELLOW}## 🧬 Physical Changes{RESET}\n")
            report.append(f"| {BOLD}Type{RESET} | {BOLD}From{RESET} | {BOLD}To{RESET} | {BOLD}Note{RESET} |")
            report.append("|------|------|-----|------|")
            
            for change in deltas["physical_changes"]:
                report.append(f"| {change['type']} | {change.get('from', 'N/A')} | {GREEN}{change.get('to', 'N/A')}{RESET} | {change.get('note', '')} |")
            
            report.append("")
        
        # Metadata Changes Table
        if deltas.get("metadata_changes"):
            report.append(f"{BOLD}{BLUE}## 📊 Metadata Changes{RESET}\n")
            report.append(f"| {BOLD}Type{RESET} | {BOLD}Details{RESET} |")
            report.append("|------|---------|")
            
            for change in deltas["metadata_changes"]:
                change_type = change['type']
                
                if change_type == "tags_added":
                    details = f"{GREEN}+{RESET} {', '.join(change['tags'])}"
                elif change_type == "tags_removed":
                    details = f"{RED}-{RESET} {', '.join(change['tags'])}"
                else:
                    details = f"{change.get('from', '')} → {change.get('to', '')}"
                
                report.append(f"| {change_type} | {details} |")
            
            report.append("")
        
        # Confidence Deltas
        if deltas.get("confidence_deltas"):
            report.append(f"{BOLD}{CYAN}## 📈 Confidence Score Progression{RESET}\n")
            report.append(f"| {BOLD}From Snapshot{RESET} | {BOLD}To Snapshot{RESET} | {BOLD}Delta{RESET} | {BOLD}Trend{RESET} |")
            report.append("|--------------|-------------|-------|-------|")
            
            for delta in deltas["confidence_deltas"]:
                delta_val = delta["delta"]
                color = GREEN if delta_val > 0 else RED if delta_val < 0 else RESET
                
                report.append(f"| {delta['from_snapshot'][:15]}... | {delta['to_snapshot'][:15]}... | {color}{delta_val:+.3f}{RESET} | {delta['direction']} |")
            
            report.append("")
        
        # Photo Additions
        if deltas.get("photo_additions"):
            report.append(f"{BOLD}{GREEN}## 📷 New Photos Discovered{RESET}\n")
            
            total_new = sum(p["new_photo_count"] for p in deltas["photo_additions"])
            report.append(f"**Total new photos**: {total_new}\n")
            
            for addition in deltas["photo_additions"]:
                report.append(f"- {BOLD}{addition['snapshot']}{RESET}: {GREEN}+{addition['new_photo_count']}{RESET} photo(s)")
            
            report.append("")
        
        # Footer
        report.append(f"{CYAN}{'─' * 55}{RESET}")
        report.append(f"{BOLD}Generated:{RESET} {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        return "\n".join(report)
    
    async def send_to_kitty(self, report: str, window_id: Optional[str] = None):
        """
        Send delta report to Kitty terminal using kitten @ send-text.
        
        Args:
            report: Markdown formatted report
            window_id: Optional specific Kitty window ID
        """
        import subprocess
        
        try:
            cmd = ["kitten", "@", "send-text"]
            
            if window_id:
                cmd.extend(["--match", f"id:{window_id}"])
            
            # Send report
            process = subprocess.run(
                cmd,
                input=report.encode(),
                capture_output=True
            )
            
            if process.returncode == 0:
                logger.info("Delta report sent to Kitty successfully")
            else:
                logger.error(f"Failed to send to Kitty: {process.stderr.decode()}")
                
        except Exception as e:
            logger.error(f"Failed to send report to Kitty: {e}")
    
    def close(self):
        """Close MongoDB connection."""
        if self.client:
            self.client.close()
            logger.info("DeltaEngine connection closed")

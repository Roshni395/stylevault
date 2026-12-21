"""Pose library with joint-angle templates, and the logic that picks poses for a look.

Angles are in degrees. Left/right are from the subject's point of view (MediaPipe indices 11-16, 23-28).
  shoulder: angle at the shoulder between hip and elbow (0 = arm down, 90 = T-pose, 180 = arm straight up)
  elbow / knee: interior angle (180 = straight)      hip: angle at the hip between shoulder and knee (180 = standing)
Only joints that matter for a pose are listed. "bend" tells the stick figure which way a forearm folds.
"""
from dataclasses import dataclass, field

JOINT_NAMES = ["l_shoulder", "r_shoulder", "l_elbow", "r_elbow", "l_hip", "r_hip", "l_knee", "r_knee"]


@dataclass(frozen=True)
class Pose:
    id: str
    name: str
    description: str
    joints: dict[str, int]
    tips: dict[str, str]
    categories: tuple[str, ...] = ()
    occasions: tuple[str, ...] = ()
    needs: tuple[str, ...] = ()
    tolerance: int = 20
    mode: str = "match"
    bend: dict[str, str] = field(default_factory=dict)

    def payload(self) -> dict:
        return {
            "id": self.id, "name": self.name, "description": self.description, "tips": self.tips,
            "template": {"joints": self.joints, "tolerance": self.tolerance, "mode": self.mode, "bend": self.bend},
        }


def tips(angle: str, framing: str, light: str) -> dict[str, str]:
    return {"angle": angle, "framing": framing, "light": light}


POSES: list[Pose] = [
    Pose("hand_on_waist", "Hand on waist", "One hand rests on the waist, the other falls relaxed. Shift weight onto one leg.",
         {"l_shoulder": 30, "l_elbow": 90, "r_shoulder": 10, "r_elbow": 170}, tips(
             "Camera at chest height, body turned 30° from the lens", "Full length or three-quarter", "Soft light from the front-side"),
         bend={"l": "down"}),
    Pose("over_the_shoulder", "Over-the-shoulder look", "Turn your back slightly and glance back at the camera.",
         {"l_elbow": 160, "r_elbow": 160, "l_shoulder": 15, "r_shoulder": 15}, tips(
             "Shoot from slightly behind, at shoulder height", "Waist up or full length", "Backlight gives a glow along the hair"),
         tolerance=25),
    Pose("walking_shot", "Walking shot", "Mid-stride, one foot ahead, arms swinging loosely, eyes off camera.",
         {"l_knee": 150, "r_knee": 175, "l_hip": 160, "r_hip": 178, "l_shoulder": 20, "r_shoulder": 20}, tips(
             "Low angle, camera slightly below the hips", "Full length with space ahead of you", "Open shade or golden hour"),
         tolerance=25),
    Pose("twirl", "Twirl", "Spin slowly so the fabric fans out. Shot as a burst, no exact angles needed.",
         {}, tips("Camera at waist height", "Full length with room around you", "Bright, even light so motion stays sharp"),
         categories=("lehenga", "dress", "anarkali", "gown", "skirt", "saree"), occasions=("sangeet", "festival", "party"),
         mode="burst"),
    Pose("seated_on_steps", "Seated on steps", "Sit on a step, knees bent, lean slightly forward with your hands relaxed.",
         {"l_knee": 90, "r_knee": 90, "l_hip": 90, "r_hip": 90}, tips(
             "Camera at eye level, a little to the side", "Full length including the steps", "Shade or evening light"),
         tolerance=25),
    Pose("pallu_hold", "Pallu hold", "Hold the pallu with one hand at the elbow so the drape falls cleanly.",
         {"l_shoulder": 40, "l_elbow": 70, "r_shoulder": 15, "r_elbow": 165}, tips(
             "Slightly angled so the pleats and pallu show", "Full length", "Soft side light to show the fabric texture"),
         categories=("saree",), occasions=("wedding", "pooja", "festival", "reception")),
    Pose("skirt_flare", "Skirt flare", "Pinch the sides of your skirt and lift outward.",
         {"l_shoulder": 35, "r_shoulder": 35, "l_elbow": 150, "r_elbow": 150, "l_knee": 175, "r_knee": 175}, tips(
             "Front on, camera at hip height", "Full length", "Even light, avoid hard shadows on the skirt"),
         categories=("lehenga", "dress", "anarkali", "gown", "skirt"), occasions=("sangeet", "mehendi", "party"),
         bend={"l": "down", "r": "down"}),
    Pose("namaste", "Namaste", "Palms together at the chest, calm smile.",
         {"l_shoulder": 25, "r_shoulder": 25, "l_elbow": 50, "r_elbow": 50}, tips(
             "Front on at chest height", "Waist up", "Warm, soft light"),
         categories=("saree", "kurta", "kurti", "anarkali", "lehenga", "salwar"), occasions=("pooja", "festival", "wedding")),
    Pose("hair_tuck", "Hair tuck", "Tuck a lock of hair behind one ear to show off the earrings.",
         {"r_shoulder": 70, "r_elbow": 50, "l_shoulder": 10, "l_elbow": 170}, tips(
             "Close up at eye level, face turned slightly away", "Head and shoulders", "Soft light on the face"),
         needs=("earrings", "jhumkas", "studs")),
    Pose("jacket_over_shoulder", "Jacket over shoulder", "Hook the jacket over one shoulder with a finger.",
         {"l_shoulder": 55, "l_elbow": 70, "r_shoulder": 12, "r_elbow": 165}, tips(
             "Slightly low, three-quarter turn", "Three-quarter length", "Overcast or window light"),
         categories=("jacket", "blazer", "shrug")),
    Pose("dupatta_drape", "Dupatta drape", "Hold both ends of the dupatta and let it frame your arms.",
         {"l_shoulder": 50, "r_shoulder": 50, "l_elbow": 110, "r_elbow": 110}, tips(
             "Front on, camera at chest height", "Three-quarter length", "Light from the front, a fan for movement"),
         categories=("dupatta", "kurta", "kurti", "salwar")),
    Pose("hands_in_pockets", "Hands in pockets", "Thumbs in pockets, weight on one leg, easy and casual.",
         {"l_shoulder": 20, "r_shoulder": 20, "l_elbow": 120, "r_elbow": 120}, tips(
             "Slightly low, relaxed three-quarter turn", "Full length", "Daylight, shade works well"),
         categories=("jeans", "trousers", "jacket", "blazer", "jumpsuit", "shorts"), occasions=("casual", "college", "travel"),
         bend={"l": "down", "r": "down"}),
    Pose("power_stance", "Power stance", "Feet shoulder-width apart, both hands on hips, chin up.",
         {"l_shoulder": 35, "r_shoulder": 35, "l_elbow": 90, "r_elbow": 90, "l_hip": 175, "r_hip": 175}, tips(
             "Slightly low angle, front on", "Full length", "Strong front light"),
         categories=("blazer", "trousers", "jumpsuit", "gown"), occasions=("office", "interview", "reception"),
         bend={"l": "down", "r": "down"}),
    Pose("bangle_showcase", "Bangle showcase", "Raise one hand near your face so the bangles and rings catch the light.",
         {"r_shoulder": 60, "r_elbow": 80, "l_shoulder": 10, "l_elbow": 170}, tips(
             "Close, slightly above eye level", "Waist up", "Soft light with a little sparkle on the jewellery"),
         needs=("bangles", "bracelet", "ring"), occasions=("wedding", "sangeet", "mehendi", "festival")),
    Pose("wall_lean", "Wall lean", "Lean a shoulder against a wall, one knee bent.",
         {"l_knee": 150, "r_knee": 175, "l_shoulder": 15, "r_shoulder": 15}, tips(
             "Camera at chest height, along the wall", "Full length", "Open shade"),
         tolerance=25),
]

POSES_BY_ID = {p.id: p for p in POSES}


def pose_score(pose: Pose, categories: set[str], occasion: str) -> float:
    score = 1.0
    if categories & set(pose.categories):
        score += 3
    if occasion in pose.occasions:
        score += 2
    if pose.needs:
        score += 2.5 if categories & set(pose.needs) else -10
    if pose.categories and not categories & set(pose.categories):
        score -= 4
    return score


def suggest_poses(categories: set[str], occasion: str, count: int = 5) -> list[Pose]:
    ranked = sorted(POSES, key=lambda p: -pose_score(p, categories, occasion))
    return ranked[:count]

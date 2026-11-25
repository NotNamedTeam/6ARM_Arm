from pathlib import Path
import xml.etree.ElementTree as ET


root = Path(__file__).resolve().parents[1]
source = root / "variants/labeler_n20_15deg_straight/export/preview.sdf"
destination = root / "lidar_gs2"
destination.mkdir(exist_ok=True)


def box(link, name, pose, size, color):
    for tag in ("visual", "collision"):
        element = ET.SubElement(link, tag, name=f"{name}_{tag}")
        ET.SubElement(element, "pose").text = pose
        geometry = ET.SubElement(element, "geometry")
        ET.SubElement(ET.SubElement(geometry, "box"), "size").text = size
        if tag == "visual":
            material = ET.SubElement(element, "material")
            for component in ("ambient", "diffuse"):
                ET.SubElement(material, component).text = color


for orientation, carton_pose, roll in [
    ("horizontal", "0 .185 .32 0 0 .1396263402", "0"),
    ("vertical", "0 .16 .32 .1396263402 0 0", "1.5707963268"),
]:
    scene = ET.parse(source)
    world = scene.getroot().find("world")
    world.set("name", f"gs2_{orientation}")
    carton = world.find("model[@name='carton_reference']/link")
    carton.find("pose").text = carton_pose
    carton.remove(carton.find("sensor"))
    world.remove(world.find("plugin[@filename='gz-sim-contact-system']"))
    sensors = ET.SubElement(world, "plugin", {
        "filename": "gz-sim-sensors-system", "name": "gz::sim::systems::Sensors",
    })
    ET.SubElement(sensors, "render_engine").text = "ogre2"
    stand = ET.SubElement(world, "model", name="gs2_stationary_mount")
    ET.SubElement(stand, "static").text = "true"
    link = ET.SubElement(stand, "link", name="mount")
    box(link, "foot", ".067 0 .008 0 0 0", ".055 .028 .008", ".23 .27 .32 1")
    box(link, "post", ".086 0 .117 0 0 0", ".012 .016 .213", ".23 .27 .32 1")
    box(link, "bracket", ".080 .001 .224 0 0 0", ".030 .016 .007", ".23 .27 .32 1")
    # Local +X is the forward ray. A 90° roll changes the scan plane to YZ.
    box(link, "sensor_envelope", f".075 .006 .230 {roll} 0 1.5707963268",
        ".010 .026 .013", ".15 .43 .68 1")
    sensor = ET.SubElement(link, "sensor", name="gs2", type="gpu_lidar")
    ET.SubElement(sensor, "pose").text = f".075 .012 .230 {roll} 0 1.5707963268"
    ET.SubElement(sensor, "topic").text = "/gs2/scan"
    ET.SubElement(sensor, "update_rate").text = "15"
    ET.SubElement(sensor, "always_on").text = "true"
    ET.SubElement(sensor, "visualize").text = "true"
    lidar = ET.SubElement(sensor, "lidar")
    angular = ET.SubElement(ET.SubElement(lidar, "scan"), "horizontal")
    for name, value in (("samples", "161"), ("resolution", "1"),
                        ("min_angle", "-0.872664626"), ("max_angle", "0.872664626")):
        ET.SubElement(angular, name).text = value
    limits = ET.SubElement(lidar, "range")
    for name, value in (("min", ".025"), ("max", ".300"), ("resolution", ".001")):
        ET.SubElement(limits, name).text = value
    ET.indent(scene, "  ")
    scene.write(destination / f"{orientation}.sdf", encoding="utf-8", xml_declaration=True)

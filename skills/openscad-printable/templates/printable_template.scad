// Printable OpenSCAD template: modules that keep every overhang at 45 degrees or steeper.
// Replace body() with your parts; keep the final single union().
$fn = 72;

wall = 2.4;   // mm
e = 0.5;      // overlap between parts

// 2D teardrop of diameter d, point up (flip = true: point down)
module tear2d(d, flip = false) {
    r = d / 2;
    mirror([0, flip ? 1 : 0, 0])
        hull() {
            circle(r = r);
            polygon([[-0.4, r * sqrt(2) - 0.6], [0.4, r * sqrt(2) - 0.6], [0, r * sqrt(2)]]);
        }
}

// teardrop hole through a round wall: subtract from a body centred on the z axis
module radial_hole(angle, z, d, depth) {
    rotate([0, 0, angle]) translate([0, 0, z]) rotate([90, 0, 90])
        linear_extrude(height = depth) tear2d(d);
}

// ring / handle in a vertical plane: outline pointed at the bottom, teardrop opening
module loop(d, t, hole) {
    rotate([90, 0, 0]) linear_extrude(height = t, center = true)
        difference() { tear2d(d, flip = true); tear2d(hole); }
}

// a base that widens at exactly 45 degrees, then goes straight up
module flared_base(d_bottom, d_top, h_total) {
    h_flare = (d_top - d_bottom) / 2;
    union() {
        cylinder(h = h_flare, d1 = d_bottom, d2 = d_top);
        translate([0, 0, h_flare - e]) cylinder(h = h_total - h_flare + e, d = d_top);
    }
}

module body() {
    flared_base(30, 50, 20);
}

union() {
    body();
}

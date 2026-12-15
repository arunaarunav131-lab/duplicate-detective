from duplicate_detective.extractors import scan_repo


def scan(tmp_path, name, content):
    (tmp_path / name).write_text(content, encoding="utf-8")
    return {e.id.split(" ", 1)[1]: e for e in scan_repo(tmp_path)}


def test_spring_joins_class_and_method_paths_and_expands_records(tmp_path):
    found = scan(tmp_path, "C.java", '''
        @RestController @RequestMapping("/a")
        public class C {
            // @GetMapping("/commented-out")
            /** Makes a thing. */
            @PostMapping(path = "/{id:[0-9]+}/b")
            public ResponseEntity<Out> make(@PathVariable Long id, @RequestBody In in) { return null; }

            @RequestMapping(value = "/c", method = RequestMethod.PATCH)
            public void touch() {}
        }
        record In(String name, List<String> tags) {}
        class Out { private String code; private int total = 0; }
    ''')
    assert set(found) == {"POST /a/{id}/b", "PATCH /a/c"}
    made = found["POST /a/{id}/b"]
    assert (made.handler, made.summary) == ("make", "Makes a thing.")
    assert made.inputs == ["id", "name", "tags"]
    assert made.outputs == ["code", "total"]


def test_fastapi_reads_router_prefix_and_models(tmp_path):
    found = scan(tmp_path, "m.py", '''
from fastapi import APIRouter
router = APIRouter(prefix="/x")
class Body(BaseModel):
    name: str
@router.put("/{item_id}", response_model=Body)
async def save(item_id: int, body: Body):
    """Save it."""
''')
    saved = found["PUT /x/{item_id}"]
    assert saved.inputs == ["item_id", "name"] and saved.outputs == ["name"]


def test_flask_reads_converters_methods_and_request_data(tmp_path):
    found = scan(tmp_path, "m.py", '''
@app.route("/t/<int:id>", methods=["GET", "POST"])
def t(id):
    return request.args.get("page"), request.json["title"], other.get("ignored")
''')
    assert set(found) == {"GET /t/{id}", "POST /t/{id}"}
    assert found["GET /t/{id}"].inputs == ["id", "page", "title"]


def test_openapi_follows_references(tmp_path):
    found = scan(tmp_path, "spec.yaml", '''
openapi: 3.0.0
paths:
  /pets:
    get:
      operationId: listPets
      responses:
        "200":
          content:
            application/json:
              schema: {type: array, items: {$ref: "#/components/schemas/Pet"}}
components: {schemas: {Pet: {type: object, properties: {name: {}, age: {}}}}}
''')
    assert found["GET /pets"].outputs == ["name", "age"]


def test_unreadable_files_are_skipped(tmp_path):
    (tmp_path / "old.py").write_text("print 'python 2'")
    (tmp_path / "chart.yaml").write_text("{{ helm }}: [")
    (tmp_path / "loop.yaml").write_text('openapi: 3\npaths: {/a: {get: {responses: {200: {$ref: "#/x"}}}}}\nx: {$ref: "#/x"}')
    assert [e.path for e in scan_repo(tmp_path)] == ["/a"]

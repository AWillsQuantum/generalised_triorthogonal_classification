// New orchestration entry point; existing key/Aut representation is unchanged.
// build.py prepends the exact frozen helper implementation, stopping before its
// original main(). This avoids changing any legacy decoder/helper behavior.

static std::uint64_t buffered_union(const std::vector<fs::path>&paths,const fs::path&target){
 if(paths.empty()||paths.size()>512||fs::exists(target))throw std::runtime_error("Fresh output and1..512 source streams required");
 std::vector<std::vector<char>> buffers(paths.size(),std::vector<char>(1<<20));
 std::vector<std::unique_ptr<std::ifstream>> streams;
 std::vector<Record> previous(paths.size());std::vector<bool> seen(paths.size(),false);
 std::priority_queue<Head,std::vector<Head>,Later> heads;
 auto advance=[&](std::size_t i){Record value{};if(read_record(*streams[i],value)){
  if(seen[i]&&!less_key(previous[i],value))throw std::runtime_error("Source is not strictly sorted");
  previous[i]=value;seen[i]=true;heads.push({value,i});}};
 for(std::size_t i=0;i<paths.size();++i){auto input=std::make_unique<std::ifstream>();input->rdbuf()->pubsetbuf(buffers[i].data(),buffers[i].size());input->open(paths[i],std::ios::binary);
  if(!*input)throw std::runtime_error("Missing sorted source");streams.push_back(std::move(input));advance(i);}
 std::ofstream out(target,std::ios::binary);if(!out)throw std::runtime_error("Cannot create exact union");
 Record last{};bool have=false;std::uint64_t unique=0;
 while(!heads.empty()){auto h=heads.top();heads.pop();
  if(have&&equal_key(last,h.row))check_equal(last,h.row);
  else{write_record(out,h.row);last=h.row;have=true;++unique;}advance(h.stream);}
 out.close();if(!out)throw std::runtime_error("Exact union close failed");return unique;
}
int main(int argc,char**argv){try{
 if(argc>1&&std::string(argv[1])=="set-union"){
  if(argc<5)throw std::runtime_error("set-union key_words fresh_output sorted_source...");
  configure(std::stoul(argv[2]));std::vector<fs::path> sources;for(int i=4;i<argc;++i)sources.emplace_back(argv[i]);
  std::cout<<"{\"unique\":"<<buffered_union(sources,argv[3])<<"}\n";return 0;
 }
 if(argc==5&&std::string(argv[1])=="decode"){
  decode(std::stoul(argv[2]),std::stoul(argv[3]),argv[4]);return 0;
 }
 throw std::runtime_error("Expected set-union or decode mode");
 }catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}

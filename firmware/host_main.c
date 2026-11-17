#include "bms_core.h"
#include <stdio.h>
int main(void) {
 struct bms_state state;struct bms_config cfg=bms_default_config();struct bms_result r;struct bms_sample x;
 bms_init(&state);
 int read_count;
 while((read_count=scanf("%lf %lf %lf %lf %lf %d", &x.time_s,&x.max_cell_v,&x.min_cell_v,&x.current_a,&x.temp_c,&x.heartbeat))!=EOF) {
  if(read_count!=6) {fprintf(stderr,"Malformed input\n");return 2;}
  if(bms_step(&state,&cfg,&x,&r)) {fprintf(stderr,"Invalid sample timestamp/config\n");return 2;}
  printf("%.9g,%u,%d,%d\n",x.time_s,r.mask,r.charge_enabled,r.discharge_enabled);
 }
 return 0;
}

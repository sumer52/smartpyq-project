import { motion } from 'framer-motion';
// A study list does not need a cursor-tracking decorative effect. Keeping this
// wrapper preserves existing layout/animation props and makes long lists calm.
export default function SpotlightCard({children,className='',spotlightColor:_spotlightColor,...props}){
  return <motion.div className={`relative ${className}`} {...props}>{children}</motion.div>;
}
